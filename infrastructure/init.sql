-- Runs once inside a new PostgreSQL cluster. Passwords never enter the SQL file.
REVOKE ALL ON DATABASE smartsupply_dev FROM PUBLIC;
REVOKE ALL ON SCHEMA public FROM PUBLIC;
DO $$
DECLARE
    r text;
BEGIN
    FOREACH r IN ARRAY ARRAY['ss_owner','ss_import','ss_reader'] LOOP
        EXECUTE format('CREATE ROLE %I LOGIN PASSWORD %L', r,
                       trim(pg_read_file('/run/secrets/' || r)));
    END LOOP;
END $$;
GRANT CONNECT ON DATABASE smartsupply_dev TO ss_owner, ss_import, ss_reader;
GRANT USAGE ON SCHEMA public TO ss_owner, ss_import, ss_reader;
GRANT CREATE ON SCHEMA public TO ss_owner;
ALTER ROLE ss_reader SET default_transaction_read_only = on;
