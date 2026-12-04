-- HESAB_EXPIRED_AZAR_CAMPAIGN_DB_GUARD_V1
-- Retire only old dated 1/2 Azar 1405 renewal messages with usersmanager.ir.
-- Preserve sent/confirmed rows, payments, subscriptions, followup states.
-- Run only AFTER verified full pg_dump, using the guarded installer.
BEGIN;
SET LOCAL lock_timeout='5s';
SET LOCAL statement_timeout='45s';
SELECT pg_advisory_xact_lock(hashtext('hesab-expired-azar-campaign-v1'));

DO $validate$
BEGIN
 IF to_regclass('public.native_sms_v2_jobs') IS NULL
 OR to_regclass('public.sms_jobs') IS NULL
 OR to_regclass('public.sms_browser_intents') IS NULL THEN
  RAISE EXCEPTION 'EXPECTED_SMS_TABLE_MISSING; no changes committed';
 END IF;
END
$validate$;

CREATE OR REPLACE FUNCTION public.hesab_expired_azar_message_guard_v1()
RETURNS trigger LANGUAGE plpgsql AS $guard$
DECLARE draft text;
BEGIN
 IF TG_TABLE_NAME = 'sms_browser_intents' THEN
   draft := NEW.body;
 ELSE
   draft := NEW.message;
 END IF;
 IF NEW.status IN ('queued','claimed','opened','pending','attempting',
                    'dispatching','operator_opened')
    AND position('usersmanager.ir' in coalesce(draft,'')) > 0
    AND (position('۱ آذر' in draft) > 0
         OR position('۲ آذر' in draft) > 0
         OR position('یکم آذر' in draft) > 0
         OR position('1 آذر' in draft) > 0
         OR position('2 آذر' in draft) > 0)
 THEN
   RAISE EXCEPTION 'EXPIRED_AZAR_1405_RENEWAL_MESSAGE_BLOCKED'
      USING ERRCODE = '23514';
 END IF;
 RETURN NEW;
END
$guard$;

DROP TRIGGER IF EXISTS hesab_expired_azar_guard_v1 ON public.native_sms_v2_jobs;
CREATE TRIGGER hesab_expired_azar_guard_v1
BEFORE INSERT OR UPDATE OF message,status ON public.native_sms_v2_jobs
FOR EACH ROW EXECUTE FUNCTION public.hesab_expired_azar_message_guard_v1();

DROP TRIGGER IF EXISTS hesab_expired_azar_guard_v1 ON public.sms_jobs;
CREATE TRIGGER hesab_expired_azar_guard_v1
BEFORE INSERT OR UPDATE OF message,status ON public.sms_jobs
FOR EACH ROW EXECUTE FUNCTION public.hesab_expired_azar_message_guard_v1();

DROP TRIGGER IF EXISTS hesab_expired_azar_guard_v1 ON public.sms_browser_intents;
CREATE TRIGGER hesab_expired_azar_guard_v1
BEFORE INSERT OR UPDATE OF body,status ON public.sms_browser_intents
FOR EACH ROW EXECUTE FUNCTION public.hesab_expired_azar_message_guard_v1();

-- No DELETE; preserve IDs and audit evidence.
WITH affected AS (
 UPDATE public.native_sms_v2_jobs
 SET status=CASE WHEN status='queued' THEN 'cancelled'
                 ELSE 'uncertain' END,
     error='Expired Azar renewal notice suppressed by operator; no delivery assumed',
     updated_at=NOW()
 WHERE status IN ('queued','claimed','opened')
   AND position('usersmanager.ir' in message)>0
   AND (position('۱ آذر' in message)>0
        OR position('۲ آذر' in message)>0
        OR position('یکم آذر' in message)>0
        OR position('1 آذر' in message)>0
        OR position('2 آذر' in message)>0)
 RETURNING id
) SELECT 'NATIVE_RETIRED', COUNT(*) FROM affected;

WITH affected AS (
 UPDATE public.sms_jobs
 SET status=CASE WHEN status='queued' THEN 'cancelled'
                 ELSE 'uncertain' END,
     error='Expired Azar renewal notice suppressed by operator; no delivery assumed',
     updated_at=NOW()
 WHERE status IN ('queued','claimed','dispatching')
   AND position('usersmanager.ir' in message)>0
   AND (position('۱ آذر' in message)>0
        OR position('۲ آذر' in message)>0
        OR position('یکم آذر' in message)>0
        OR position('1 آذر' in message)>0
        OR position('2 آذر' in message)>0)
 RETURNING id
) SELECT 'LEGACY_RETIRED', COUNT(*) FROM affected;

WITH affected AS (
 UPDATE public.sms_browser_intents
 SET status='cancelled',updated_at=NOW()
 WHERE status='pending'
   AND position('usersmanager.ir' in body)>0
   AND (position('۱ آذر' in body)>0
        OR position('۲ آذر' in body)>0
        OR position('یکم آذر' in body)>0
        OR position('1 آذر' in body)>0
        OR position('2 آذر' in body)>0)
 RETURNING id
) SELECT 'BROWSER_RETIRED', COUNT(*) FROM affected;

COMMIT;
