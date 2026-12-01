CREATE SEQUENCE seq_event_id
  START WITH 1000
  INCREMENT BY 1
  NOCACHE
  NOCYCLE;

CREATE SEQUENCE seq_ticket_id
  START WITH 5000
  INCREMENT BY 1
  NOCACHE
  NOCYCLE;

CREATE SEQUENCE seq_purchase_id
  START WITH 10000
  INCREMENT BY 1
  NOCACHE
  NOCYCLE;

CREATE OR REPLACE TRIGGER trg_ticket_biu
BEFORE INSERT OR UPDATE ON sporting_event_ticket
FOR EACH ROW
BEGIN
  IF INSERTING THEN
    IF :NEW.ticket_id IS NULL THEN
      SELECT seq_ticket_id.NEXTVAL INTO :NEW.ticket_id FROM DUAL;
    END IF;
    IF :NEW.created_at IS NULL THEN
      :NEW.created_at := SYSDATE;
    END IF;
  END IF;

  :NEW.updated_at := SYSDATE;
END;
/

CREATE OR REPLACE TRIGGER trg_purchase_hist_bi
BEFORE INSERT ON ticket_purchase_hist
FOR EACH ROW
BEGIN
  IF :NEW.purchase_id IS NULL THEN
    SELECT seq_purchase_id.NEXTVAL INTO :NEW.purchase_id FROM DUAL;
  END IF;

  IF :NEW.purchased_at IS NULL THEN
    :NEW.purchased_at := SYSDATE;
  END IF;
END;
/