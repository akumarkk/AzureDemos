-- Core tables for the Oracle ticketing application

CREATE TABLE sporting_events (
  event_id      NUMBER(10)     CONSTRAINT pk_sporting_events PRIMARY KEY,
  event_name    VARCHAR2(120)  CONSTRAINT nn_event_name NOT NULL,
  event_date    DATE           CONSTRAINT nn_event_date NOT NULL,
  venue_name    VARCHAR2(100)  CONSTRAINT nn_venue_name NOT NULL,
  total_seats   NUMBER(10)     CONSTRAINT nn_total_seats NOT NULL
);

CREATE TABLE seat_tiers (
  tier_id        NUMBER(10)     CONSTRAINT pk_seat_tiers PRIMARY KEY,
  parent_tier_id NUMBER(10)     CONSTRAINT fk_seat_tiers_parent REFERENCES seat_tiers(tier_id),
  tier_code      VARCHAR2(30)   CONSTRAINT nn_tier_code NOT NULL,
  tier_name      VARCHAR2(80)   CONSTRAINT nn_tier_name NOT NULL,
  price_factor   NUMBER(5,2)    DEFAULT 1.00 CONSTRAINT nn_price_factor NOT NULL
);

CREATE TABLE sporting_event_ticket (
  ticket_id      NUMBER(10)     CONSTRAINT pk_sporting_event_ticket PRIMARY KEY,
  event_id       NUMBER(10)     CONSTRAINT nn_ticket_event NOT NULL
                                REFERENCES sporting_events(event_id),
  tier_id        NUMBER(10)     CONSTRAINT nn_ticket_tier NOT NULL
                                REFERENCES seat_tiers(tier_id),
  seat_label     VARCHAR2(20)   CONSTRAINT nn_seat_label NOT NULL,
  price_amount   NUMBER(10,2)   CONSTRAINT nn_price_amount NOT NULL,
  ticket_status  VARCHAR2(20)   DEFAULT 'AVAILABLE' CONSTRAINT nn_ticket_status NOT NULL,
  holder_email   VARCHAR2(120),
  created_at     DATE           DEFAULT SYSDATE CONSTRAINT nn_ticket_created NOT NULL,
  updated_at     DATE           DEFAULT SYSDATE CONSTRAINT nn_ticket_updated NOT NULL,
  CONSTRAINT ck_ticket_status CHECK (ticket_status IN ('AVAILABLE', 'RESERVED', 'SOLD', 'CANCELLED')),
  CONSTRAINT uq_event_seat UNIQUE (event_id, seat_label)
);

CREATE TABLE ticket_purchase_hist (
  purchase_id    NUMBER(10)     CONSTRAINT pk_ticket_purchase_hist PRIMARY KEY,
  ticket_id      NUMBER(10)     CONSTRAINT nn_hist_ticket NOT NULL
                                REFERENCES sporting_event_ticket(ticket_id),
  buyer_email    VARCHAR2(120)  CONSTRAINT nn_hist_buyer NOT NULL,
  paid_amount    NUMBER(10,2)   CONSTRAINT nn_hist_amount NOT NULL,
  payment_ref    VARCHAR2(64),
  purchased_at   DATE           DEFAULT SYSDATE CONSTRAINT nn_hist_purchased NOT NULL
);

CREATE INDEX idx_ticket_event_status ON sporting_event_ticket(event_id, ticket_status);
CREATE INDEX idx_hist_ticket_id ON ticket_purchase_hist(ticket_id);