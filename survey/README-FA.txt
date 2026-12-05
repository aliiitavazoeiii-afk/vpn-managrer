بسته نصب نظرسنجی حساب VPN - نسخه ۱

مبنا: ساختار موجود در شاخه feat/private-npvs-user-files-v1 از مخزن vpn-managrer.
این بسته روی سرور اجرا نشده است و نصب‌کننده فقط در صورت تطبیق ساختار سرور با پیش‌نیازها اجازه تغییر می‌دهد.

طراحی:
- ابتدا نشست‌های قدیمی در سمت سرور رد می‌شوند؛ SECRET تغییر نمی‌کند.
- پس از ورود مجدد به پنل V2، کاربران واجد شرایط به /survey هدایت می‌شوند.
- واجد شرایط بودن فقط با ثبت قبلی success/visit در customer_portal_login_events و داشتن شماره در subscriptions مشخص می‌شود.
- فهرست واجدان شرایط در لحظه نصب یک بار ثبت می‌شود؛ بعداً کاربر تازه وارد به آن اضافه نمی‌شود.
- برای هر شماره موبایل فقط یک نظر ذخیره می‌شود، همراه نام ثبت‌شده.
- پس از تکمیل، همان کوکی معتبر به پنل اصلی دسترسی دارد و نظرسنجی دوباره نشان داده نمی‌شود.
- در پنل مدیریت: /survey-results شامل شماره، نام، فیلتر وضعیت و پاسخ‌های کامل.
- نسخه Noto Sans Arabic به صورت آنلاین از Google Fonts خوانده می‌شود. اگر دسترسی مسدود باشد، مرورگر از Tahoma استفاده می‌کند.
- در اجرای فعلی `/my` قدیمی به `/` هدایت می‌شود تا نشست‌های قدیمی مسیر دور زدن نظرسنجی نداشته باشند.
- مسیرهای اصلی پرداخت V2 و callback در این نصب تغییر کد ندارند، اما کاربران مشمول تا تکمیل نظرسنجی به صفحات پرداخت پنل دسترسی ندارند.
- این بسته احراز مالکیت شماره تلفن را اضافه نمی‌کند. سیستم فعلی V2 ورود با شماره موجود در سامانه دارد (بدون OTP).

پیش‌نیاز:
- سرور اصلی پنل VPN با مسیر /opt/vpn-control-center
- Docker Compose app، customer-portal و db فعال و سالم
- overlays موجود login_activity.py و portal_login_report.py همراه اتصال صحیح به container
- overlay خدمات مشتری نسخه ۴ و ثبت سوابق ورود فعال
- python3 و دستورهای docker, docker compose موجود
- دسترسی root و فضای دیسک کافی برای بکاپ pg_dump

مراحل پیشنهادی:
۱) فایل ZIP را روی کامپیوتر دانلود کن.
۲) با SCP به /root سرور کپی کن.
۳) روی سرور:
  mkdir -p /root/hesab_survey_bundle_v1
  python3 -m zipfile -e /root/hesab_survey_bundle_v1.zip /root/hesab_survey_bundle_v1
  bash /root/hesab_survey_bundle_v1/install.sh

پس از نصب خروجی‌های زیر انتظار می‌روند:
  SOURCE_SYNTAX=PASS
  PORTAL_PREFLIGHT=PASS
  ADMIN_PREFLIGHT=PASS
  DB_BACKUP=PASS
  FROZEN_ELIGIBLE_USERS=<number>
  OLD_SESSIONS_INVALIDATED=YES
  ADMIN_SURVEY_ROUTE_PROTECTED=YES
  SURVEY_INSTALL=SUCCESS

بکاپ روی سرور در /root/hesab-survey-backup-... ایجاد می‌شود و دستور rollback:
  bash /root/hesab_survey_bundle_v1/rollback.sh /root/hesab-survey-backup-<timestamp>
بازگشت کد هیچ پاسخی را از جدول نظرسنجی حذف نمی‌کند.

نکات:
- قبل از نصب، از خروجی و بکاپ مستقل سرور خودت نیز مطمئن شو.
- پس از نصب، یک شماره واجد شرایط و یک شماره جدید را آزمایش کن.
- در صورت خطای preflight، نصب به جای حدس‌زدن یا تغییر اجباری سرویس متوقف می‌شود.
- اگر جدول‌های نظرسنجی از نصب ناموفق قبلی ایجاد شده باشند، نصب مجدد خودکار عمداً مسدود می‌شود تا فهرست مشمولان بازنویسی نشود.
- هر تغییر بعدی در فونت با بروزرسانی طرح و بازنصب برنامه امکان‌پذیر است؛ فایل مستقل survey.html نیز در ZIP برای نگهداری طرح موجود است.
