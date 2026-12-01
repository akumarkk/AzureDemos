-- Realistic baseline seed data for Oracle ticketing schema

-- Seating hierarchy (Floor -> Lower Bowl -> Club / VIP)
INSERT INTO seat_tiers (tier_id, parent_tier_id, tier_code, tier_name, price_factor)
VALUES (1, NULL, 'GA', 'General Seating', 1.00);

INSERT INTO seat_tiers (tier_id, parent_tier_id, tier_code, tier_name, price_factor)
VALUES (2, 1, 'LOWER', 'Lower Bowl', 1.50);

INSERT INTO seat_tiers (tier_id, parent_tier_id, tier_code, tier_name, price_factor)
VALUES (3, 2, 'FLOOR', 'Courtside / Field Floor', 2.25);

INSERT INTO seat_tiers (tier_id, parent_tier_id, tier_code, tier_name, price_factor)
VALUES (4, 2, 'VIP', 'VIP Lounge & Club', 3.00);

-- Events
INSERT INTO sporting_events (event_id, event_name, event_date, venue_name, total_seats)
VALUES (
  101,
  'Pacific Cup Championship Final',
  TO_DATE('2027-05-22 19:00:00', 'YYYY-MM-DD HH24:MI:SS'),
  'Harbor Arena',
  6
);

INSERT INTO sporting_events (event_id, event_name, event_date, venue_name, total_seats)
VALUES (
  102,
  'Bayfront Derby Match',
  TO_DATE('2027-06-10 17:30:00', 'YYYY-MM-DD HH24:MI:SS'),
  'Bayfront Stadium',
  4
);

-- Tickets (mix of AVAILABLE and SOLD, with an empty-string holder_email edge case)
INSERT INTO sporting_event_ticket (ticket_id, event_id, tier_id, seat_label, price_amount, ticket_status, holder_email)
VALUES (10001, 101, 3, 'FL-01', 337.50, 'SOLD', 'alex.rivera@example.com');

INSERT INTO sporting_event_ticket (ticket_id, event_id, tier_id, seat_label, price_amount, ticket_status, holder_email)
VALUES (10002, 101, 3, 'FL-02', 337.50, 'AVAILABLE', NULL);

INSERT INTO sporting_event_ticket (ticket_id, event_id, tier_id, seat_label, price_amount, ticket_status, holder_email)
VALUES (10003, 101, 2, 'LB-10', 225.00, 'AVAILABLE', '');

INSERT INTO sporting_event_ticket (ticket_id, event_id, tier_id, seat_label, price_amount, ticket_status, holder_email)
VALUES (10004, 101, 2, 'LB-11', 225.00, 'AVAILABLE', NULL);

INSERT INTO sporting_event_ticket (ticket_id, event_id, tier_id, seat_label, price_amount, ticket_status, holder_email)
VALUES (10005, 101, 4, 'VIP-01', 450.00, 'AVAILABLE', NULL);

INSERT INTO sporting_event_ticket (ticket_id, event_id, tier_id, seat_label, price_amount, ticket_status, holder_email)
VALUES (10006, 101, 1, 'GA-50', 150.00, 'AVAILABLE', NULL);

INSERT INTO sporting_event_ticket (ticket_id, event_id, tier_id, seat_label, price_amount, ticket_status, holder_email)
VALUES (10007, 102, 2, 'LB-01', 180.00, 'AVAILABLE', NULL);

INSERT INTO sporting_event_ticket (ticket_id, event_id, tier_id, seat_label, price_amount, ticket_status, holder_email)
VALUES (10008, 102, 1, 'GA-12', 120.00, 'AVAILABLE', NULL);

-- Initial purchase history for already-sold ticket 10001
INSERT INTO ticket_purchase_hist (purchase_id, ticket_id, buyer_email, paid_amount, payment_ref, purchased_at)
VALUES (9001, 10001, 'alex.rivera@example.com', 337.50, 'PAY-SEED-001', TO_DATE('2027-01-15 10:15:00', 'YYYY-MM-DD HH24:MI:SS'));

COMMIT;