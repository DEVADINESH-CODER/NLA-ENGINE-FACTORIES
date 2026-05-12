-- Destructive: drops all objects in public schema. Use on a dedicated dev database only.
DROP SCHEMA public CASCADE;
CREATE SCHEMA public;
GRANT ALL ON SCHEMA public TO public;
