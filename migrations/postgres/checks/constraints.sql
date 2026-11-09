-- Expected: the overlapping hold and the supplier-less publish both FAIL; 2 claims remain.
\set ON_ERROR_STOP 0
INSERT INTO listings (id, kind, category_id, destination_id, title) VALUES ('00000000-0000-0000-0000-000000000001','accommodation','accommodation.villas','lk-southern-galle','Test villa');
INSERT INTO inventory_units (id, listing_id, label) VALUES ('00000000-0000-0000-0000-0000000000a1','00000000-0000-0000-0000-000000000001','Whole villa');
INSERT INTO inventory_claims (unit_id, during, kind) VALUES ('00000000-0000-0000-0000-0000000000a1', '[2026-12-01,2026-12-05)', 'booking');
-- overlapping hold must be rejected
INSERT INTO inventory_claims (unit_id, during, kind, expires_at) VALUES ('00000000-0000-0000-0000-0000000000a1', '[2026-12-04,2026-12-08)', 'hold', now()+interval '15 min');
-- adjacent stay is fine
INSERT INTO inventory_claims (unit_id, during, kind) VALUES ('00000000-0000-0000-0000-0000000000a1', '[2026-12-05,2026-12-08)', 'booking');
-- a reference listing cannot be published without a supplier
UPDATE listings SET status='published' WHERE id='00000000-0000-0000-0000-000000000001';
SELECT count(*) AS claims FROM inventory_claims;
SELECT count(*) AS destinations FROM destinations; SELECT count(*) AS categories FROM service_categories;
