-- Oracle PL/SQL package for ticket purchasing and tier hierarchy lookup

CREATE OR REPLACE PACKAGE pkg_ticketing AS
  TYPE t_tier_cur IS REF CURSOR;

  PROCEDURE purchase_ticket (
    p_ticket_id    IN  sporting_event_ticket.ticket_id%TYPE,
    p_buyer_email  IN  VARCHAR2,
    p_payment_ref  IN  VARCHAR2 DEFAULT NULL,
    p_purchase_id  OUT ticket_purchase_hist.purchase_id%TYPE,
    p_paid_amount  OUT ticket_purchase_hist.paid_amount%TYPE
  );

  FUNCTION get_event_revenue (
    p_event_id IN sporting_events.event_id%TYPE
  ) RETURN NUMBER;

  PROCEDURE list_tier_hierarchy (
    p_root_tier_id IN NUMBER,
    p_cursor       OUT t_tier_cur
  );
END pkg_ticketing;
/

CREATE OR REPLACE PACKAGE BODY pkg_ticketing AS
  PROCEDURE purchase_ticket (
    p_ticket_id    IN  sporting_event_ticket.ticket_id%TYPE,
    p_buyer_email  IN  VARCHAR2,
    p_payment_ref  IN  VARCHAR2 DEFAULT NULL,
    p_purchase_id  OUT ticket_purchase_hist.purchase_id%TYPE,
    p_paid_amount  OUT ticket_purchase_hist.paid_amount%TYPE
  ) AS
    v_status  sporting_event_ticket.ticket_status%TYPE;
    v_price   sporting_event_ticket.price_amount%TYPE;
    v_email   VARCHAR2(120) := TRIM(p_buyer_email);
  BEGIN
    IF v_email IS NULL THEN
      RAISE_APPLICATION_ERROR(-20010, 'Buyer email is required');
    END IF;

    SELECT ticket_status, price_amount
      INTO v_status, v_price
      FROM sporting_event_ticket
     WHERE ticket_id = p_ticket_id
       FOR UPDATE;

    IF v_status != 'AVAILABLE' THEN
      RAISE_APPLICATION_ERROR(-20011, 'Ticket is not available for purchase');
    END IF;

    UPDATE sporting_event_ticket
       SET ticket_status = 'SOLD',
           holder_email  = v_email
     WHERE ticket_id = p_ticket_id;

    SELECT seq_purchase_id.NEXTVAL INTO p_purchase_id FROM DUAL;

    INSERT INTO ticket_purchase_hist (
      purchase_id,
      ticket_id,
      buyer_email,
      paid_amount,
      payment_ref,
      purchased_at
    ) VALUES (
      p_purchase_id,
      p_ticket_id,
      v_email,
      v_price,
      p_payment_ref,
      SYSDATE
    );

    p_paid_amount := v_price;
  EXCEPTION
    WHEN NO_DATA_FOUND THEN
      RAISE_APPLICATION_ERROR(-20012, 'Ticket does not exist');
  END purchase_ticket;

  FUNCTION get_event_revenue (
    p_event_id IN sporting_events.event_id%TYPE
  ) RETURN NUMBER AS
    v_total NUMBER(12,2);
  BEGIN
    SELECT NVL(SUM(h.paid_amount), 0)
      INTO v_total
      FROM ticket_purchase_hist h
      JOIN sporting_event_ticket t ON t.ticket_id = h.ticket_id
     WHERE t.event_id = p_event_id;

    RETURN v_total;
  END get_event_revenue;

  PROCEDURE list_tier_hierarchy (
    p_root_tier_id IN NUMBER,
    p_cursor       OUT t_tier_cur
  ) AS
  BEGIN
    OPEN p_cursor FOR
      SELECT tier_id,
             parent_tier_id,
             tier_code,
             tier_name,
             LEVEL AS depth,
             SYS_CONNECT_BY_PATH(tier_code, ' / ') AS tier_path
        FROM seat_tiers
       START WITH tier_id = p_root_tier_id
     CONNECT BY PRIOR tier_id = parent_tier_id
       ORDER SIBLINGS BY tier_code;
  END list_tier_hierarchy;
END pkg_ticketing;
/