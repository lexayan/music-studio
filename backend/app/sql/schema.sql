-- =====================================================================
-- АИС «Музыкальная студия»: физическая схема базы данных (PostgreSQL 15+)
-- =====================================================================

CREATE EXTENSION IF NOT EXISTS btree_gist;  -- нужно для ограничений-исключений по (id, интервал)

-- ---------- домены ----------
CREATE DOMAIN money_amount AS numeric(12, 2) CHECK (VALUE >= 0);
CREATE DOMAIN email_address AS varchar(150)
    CHECK (VALUE ~* '^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$');
CREATE DOMAIN phone_number AS varchar(30) CHECK (VALUE ~ '^[0-9+() -]{5,30}$');

-- ---------- справочники ----------
CREATE TABLE engineers (
    id              serial PRIMARY KEY,
    full_name       varchar(150) NOT NULL,
    specialization  varchar(100) NOT NULL,
    phone           phone_number,
    email           email_address,
    hourly_rate     money_amount NOT NULL DEFAULT 0,
    is_active       boolean NOT NULL DEFAULT true
);

CREATE TABLE clients (
    id                serial PRIMARY KEY,
    full_name         varchar(150) NOT NULL,
    stage_name        varchar(150),
    phone             phone_number,
    email             email_address,
    discount_percent  integer NOT NULL DEFAULT 0
                      CONSTRAINT client_discount_range CHECK (discount_percent BETWEEN 0 AND 100),
    notes             text,
    created_at        timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_clients_full_name ON clients (full_name);

CREATE TABLE users (
    id               serial PRIMARY KEY,
    username         varchar(50) NOT NULL UNIQUE CHECK (length(username) >= 3),
    full_name        varchar(150) NOT NULL,
    hashed_password  varchar(255) NOT NULL,
    role             varchar(20) NOT NULL DEFAULT 'manager'
                     CHECK (role IN ('admin', 'manager', 'engineer', 'client')),
    is_active        boolean NOT NULL DEFAULT true,
    engineer_id      integer REFERENCES engineers (id) ON DELETE SET NULL,
    client_id        integer UNIQUE REFERENCES clients (id) ON DELETE CASCADE,
    created_at       timestamptz NOT NULL DEFAULT now(),
    -- учётная запись клиента всегда привязана к карточке клиента, сотрудника — никогда
    CONSTRAINT user_client_link CHECK ((role = 'client') = (client_id IS NOT NULL))
);

CREATE TABLE rooms (
    id           serial PRIMARY KEY,
    name         varchar(100) NOT NULL UNIQUE,
    description  text,
    area_m2      integer CHECK (area_m2 >= 0),
    capacity     integer NOT NULL DEFAULT 1 CHECK (capacity >= 1),
    hourly_rate  money_amount NOT NULL DEFAULT 0,
    is_active    boolean NOT NULL DEFAULT true
);

CREATE TABLE equipment (
    id             serial PRIMARY KEY,
    name           varchar(150) NOT NULL,
    category       varchar(50) NOT NULL,
    serial_number  varchar(100) UNIQUE,
    room_id        integer REFERENCES rooms (id) ON DELETE SET NULL,
    status         varchar(20) NOT NULL DEFAULT 'available'
                   CHECK (status IN ('available', 'in_use', 'repair', 'decommissioned')),
    purchase_date  date,
    price          money_amount
);

CREATE TABLE services (
    id           serial PRIMARY KEY,
    name         varchar(150) NOT NULL UNIQUE,
    description  text,
    price        money_amount NOT NULL DEFAULT 0,
    unit         varchar(20) NOT NULL DEFAULT 'hour' CHECK (unit IN ('hour', 'track', 'fixed')),
    is_active    boolean NOT NULL DEFAULT true
);

-- ---------- проекты и треки ----------
CREATE TABLE projects (
    id           serial PRIMARY KEY,
    title        varchar(200) NOT NULL,
    client_id    integer NOT NULL REFERENCES clients (id) ON DELETE RESTRICT,
    engineer_id  integer REFERENCES engineers (id) ON DELETE SET NULL,
    genre        varchar(80),
    status       varchar(20) NOT NULL DEFAULT 'planned'
                 CHECK (status IN ('planned', 'in_progress', 'mixing', 'mastering', 'completed', 'cancelled')),
    start_date   date,
    deadline     date,
    notes        text,
    CONSTRAINT project_dates_order CHECK (deadline IS NULL OR start_date IS NULL OR deadline >= start_date)
);

CREATE TABLE tracks (
    id            serial PRIMARY KEY,
    project_id    integer NOT NULL REFERENCES projects (id) ON DELETE CASCADE,
    position      integer NOT NULL DEFAULT 1 CHECK (position >= 1),
    title         varchar(200) NOT NULL,
    duration_sec  integer CHECK (duration_sec >= 0),
    status        varchar(20) NOT NULL DEFAULT 'recording'
                  CHECK (status IN ('recording', 'editing', 'mixing', 'mastering', 'done'))
);

-- ---------- бронирования ----------
CREATE TABLE bookings (
    id           serial PRIMARY KEY,
    client_id    integer NOT NULL REFERENCES clients (id) ON DELETE RESTRICT,
    room_id      integer NOT NULL REFERENCES rooms (id) ON DELETE RESTRICT,
    engineer_id  integer REFERENCES engineers (id) ON DELETE SET NULL,
    service_id   integer REFERENCES services (id) ON DELETE SET NULL,
    project_id   integer REFERENCES projects (id) ON DELETE SET NULL,
    start_time   timestamptz NOT NULL,
    end_time     timestamptz NOT NULL,
    status       varchar(20) NOT NULL DEFAULT 'scheduled'
                 CHECK (status IN ('scheduled', 'confirmed', 'completed', 'cancelled')),
    total_cost   money_amount NOT NULL DEFAULT 0,
    source       varchar(10) NOT NULL DEFAULT 'staff' CHECK (source IN ('staff', 'client')),
    notes        text,
    created_at   timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT booking_time_order CHECK (end_time > start_time),
    -- один зал и один звукорежиссёр не могут быть заняты в пересекающиеся интервалы
    CONSTRAINT booking_room_no_overlap EXCLUDE USING gist (
        room_id WITH =, tstzrange(start_time, end_time) WITH &&
    ) WHERE (status <> 'cancelled'),
    CONSTRAINT booking_engineer_no_overlap EXCLUDE USING gist (
        engineer_id WITH =, tstzrange(start_time, end_time) WITH &&
    ) WHERE (status <> 'cancelled' AND engineer_id IS NOT NULL)
);
CREATE INDEX ix_bookings_start ON bookings (start_time);
CREATE INDEX ix_bookings_client ON bookings (client_id);

CREATE TABLE payments (
    id          serial PRIMARY KEY,
    client_id   integer NOT NULL REFERENCES clients (id) ON DELETE RESTRICT,
    booking_id  integer REFERENCES bookings (id) ON DELETE SET NULL,
    amount      numeric(12, 2) NOT NULL CONSTRAINT payment_positive CHECK (amount > 0),
    method      varchar(20) NOT NULL DEFAULT 'card' CHECK (method IN ('cash', 'card', 'transfer')),
    paid_at     timestamptz NOT NULL DEFAULT now(),
    comment     text
);
CREATE INDEX ix_payments_client ON payments (client_id);

-- =====================================================================
-- Функции и триггеры
-- =====================================================================

-- Расчёт стоимости сессии: зал + звукорежиссёр + услуга, со скидкой клиента.
CREATE FUNCTION calc_booking_quote(
    p_client integer, p_room integer, p_engineer integer, p_service integer,
    p_start timestamptz, p_end timestamptz
) RETURNS TABLE (hours numeric, room_cost numeric, engineer_cost numeric,
                 service_cost numeric, discount_percent integer, total_cost numeric)
LANGUAGE plpgsql STABLE AS $$
DECLARE
    v_hours numeric := extract(epoch FROM p_end - p_start) / 3600;
    v_room numeric; v_eng numeric := 0; v_srv numeric := 0; v_disc integer;
BEGIN
    SELECT hourly_rate INTO v_room FROM rooms WHERE id = p_room;
    SELECT c.discount_percent INTO v_disc FROM clients c WHERE c.id = p_client;
    IF v_room IS NULL OR v_disc IS NULL THEN
        RAISE EXCEPTION 'Клиент или зал не найдены' USING ERRCODE = 'foreign_key_violation';
    END IF;
    IF p_engineer IS NOT NULL THEN
        SELECT hourly_rate * v_hours INTO v_eng FROM engineers WHERE id = p_engineer;
    END IF;
    IF p_service IS NOT NULL THEN
        SELECT CASE WHEN unit = 'hour' THEN price * v_hours ELSE price END
          INTO v_srv FROM services WHERE id = p_service;
    END IF;
    RETURN QUERY SELECT
        round(v_hours, 2), round(v_room * v_hours, 2), round(coalesce(v_eng, 0), 2),
        round(coalesce(v_srv, 0), 2), v_disc,
        round((v_room * v_hours + coalesce(v_eng, 0) + coalesce(v_srv, 0)) * (100 - v_disc) / 100, 2);
END;
$$;

-- Стоимость брони всегда пересчитывается в БД, клиентское значение игнорируется.
CREATE FUNCTION trg_bookings_set_cost() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    SELECT q.total_cost INTO NEW.total_cost
      FROM calc_booking_quote(NEW.client_id, NEW.room_id, NEW.engineer_id, NEW.service_id,
                              NEW.start_time, NEW.end_time) AS q;
    RETURN NEW;
END;
$$;

CREATE TRIGGER bookings_set_cost
    BEFORE INSERT OR UPDATE OF client_id, room_id, engineer_id, service_id, start_time, end_time
    ON bookings FOR EACH ROW EXECUTE FUNCTION trg_bookings_set_cost();

-- Когда по проекту проведена первая сессия, проект из «запланирован» переходит в «запись».
CREATE FUNCTION trg_bookings_advance_project() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.status = 'completed' AND NEW.project_id IS NOT NULL THEN
        UPDATE projects SET status = 'in_progress'
         WHERE id = NEW.project_id AND status = 'planned';
    END IF;
    RETURN NULL;
END;
$$;

CREATE TRIGGER bookings_advance_project
    AFTER INSERT OR UPDATE OF status ON bookings
    FOR EACH ROW EXECUTE FUNCTION trg_bookings_advance_project();

-- Загрузка залов за период: часы сессий и процент от рабочего времени.
CREATE FUNCTION rep_room_utilization(p_from timestamptz, p_to timestamptz, p_available_hours numeric)
RETURNS TABLE (room_id integer, room_name varchar, sessions bigint, hours numeric,
               utilization_percent numeric, revenue numeric)
LANGUAGE sql STABLE AS $$
    SELECT r.id, r.name, count(b.id),
           round(coalesce(sum(extract(epoch FROM b.end_time - b.start_time)) / 3600, 0), 1),
           round(coalesce(sum(extract(epoch FROM b.end_time - b.start_time)) / 3600, 0)
                 / nullif(p_available_hours, 0) * 100, 1),
           coalesce(sum(b.total_cost), 0)
      FROM rooms r
      LEFT JOIN bookings b ON b.room_id = r.id AND b.status <> 'cancelled'
                          AND b.start_time >= p_from AND b.start_time < p_to
     GROUP BY r.id, r.name
     ORDER BY r.name;
$$;

-- Нагрузка звукорежиссёров за период.
CREATE FUNCTION rep_engineer_load(p_from timestamptz, p_to timestamptz)
RETURNS TABLE (engineer_id integer, full_name varchar, sessions bigint, hours numeric, revenue numeric)
LANGUAGE sql STABLE AS $$
    SELECT e.id, e.full_name, count(b.id),
           round(coalesce(sum(extract(epoch FROM b.end_time - b.start_time)) / 3600, 0), 1),
           coalesce(sum(b.total_cost), 0)
      FROM engineers e
      LEFT JOIN bookings b ON b.engineer_id = e.id AND b.status <> 'cancelled'
                          AND b.start_time >= p_from AND b.start_time < p_to
     GROUP BY e.id, e.full_name
     ORDER BY e.full_name;
$$;

-- =====================================================================
-- Представления
-- =====================================================================

-- Бронирование вместе со связанными объектами (для списков и расписания).
CREATE VIEW v_bookings AS
SELECT b.*,
       json_build_object('id', c.id, 'full_name', c.full_name, 'stage_name', c.stage_name) AS client,
       json_build_object('id', r.id, 'name', r.name) AS room,
       CASE WHEN e.id IS NULL THEN NULL ELSE json_build_object('id', e.id, 'full_name', e.full_name) END AS engineer,
       CASE WHEN s.id IS NULL THEN NULL ELSE json_build_object('id', s.id, 'name', s.name) END AS service,
       CASE WHEN p.id IS NULL THEN NULL ELSE json_build_object('id', p.id, 'title', p.title) END AS project
  FROM bookings b
  JOIN clients c ON c.id = b.client_id
  JOIN rooms r ON r.id = b.room_id
  LEFT JOIN engineers e ON e.id = b.engineer_id
  LEFT JOIN services s ON s.id = b.service_id
  LEFT JOIN projects p ON p.id = b.project_id;

-- Проект с клиентом, звукорежиссёром и списком треков.
CREATE VIEW v_projects AS
SELECT p.*,
       json_build_object('id', c.id, 'full_name', c.full_name, 'stage_name', c.stage_name) AS client,
       CASE WHEN e.id IS NULL THEN NULL ELSE json_build_object('id', e.id, 'full_name', e.full_name) END AS engineer,
       coalesce((SELECT json_agg(t ORDER BY t.position, t.id) FROM tracks t WHERE t.project_id = p.id),
                '[]'::json) AS tracks
  FROM projects p
  JOIN clients c ON c.id = p.client_id
  LEFT JOIN engineers e ON e.id = p.engineer_id;

-- Клиент с логином личного кабинета.
CREATE VIEW v_clients AS
SELECT c.*, u.username AS portal_login
  FROM clients c
  LEFT JOIN users u ON u.client_id = c.id;

-- Взаиморасчёты: оказано услуг (проведённые сессии) минус оплачено.
CREATE VIEW v_client_balances AS
SELECT c.id AS client_id, c.full_name, c.stage_name,
       coalesce(bl.billed, 0) AS billed,
       coalesce(pd.paid, 0) AS paid,
       coalesce(bl.billed, 0) - coalesce(pd.paid, 0) AS debt
  FROM clients c
  LEFT JOIN (SELECT client_id, sum(total_cost) AS billed FROM bookings
              WHERE status = 'completed' GROUP BY client_id) bl ON bl.client_id = c.id
  LEFT JOIN (SELECT client_id, sum(amount) AS paid FROM payments GROUP BY client_id) pd ON pd.client_id = c.id;

-- Оборудование с названием зала.
CREATE VIEW v_equipment AS
SELECT eq.*,
       CASE WHEN r.id IS NULL THEN NULL ELSE json_build_object('id', r.id, 'name', r.name) END AS room
  FROM equipment eq
  LEFT JOIN rooms r ON r.id = eq.room_id;

-- Оплаты с клиентом.
CREATE VIEW v_payments AS
SELECT pm.*,
       json_build_object('id', c.id, 'full_name', c.full_name, 'stage_name', c.stage_name) AS client
  FROM payments pm
  JOIN clients c ON c.id = pm.client_id;
