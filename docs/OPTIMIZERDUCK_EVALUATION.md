# تقييم optimizerDuck كمصدر إلهام لـ manjaro-care (2026-12-20)

> سجل تقييم موثّق: مقارنة أداة تحسين Windows مفتوحة المصدر
> [optimizerDuck](https://github.com/itsfatduck/optimizerDuck) (GPL-3.0) مع وحدات
> manjaro-care القائمة، بناءً على طلبٍ ورد في محادثة استشارية
> ([نص مشترك](https://chat.deepseek.com/share/614n3qlc8gigb248jo)): «استخدام
> المشروع هذا لتطوير مشروعي manjaro-care». هذا الملف لا يحوي أي كود منقول —
> توصيف وظيفي وخريطة تقابل وحكم نهائي فقط.

## القاعدة القانونية أولاً: GPL-3.0 مقابل MIT

| | optimizerDuck | manjaro-care |
|---|---|---|
| الرخصة | **GPL-3.0** | **MIT** |

- **MIT**: رخصة متساهلة — يُسمح بالاستخدام والتعديل وإعادة التوزيع والاستخدام
  التجاري بشرط واحد: الإبقاء على إشعار الحقوق والنص الأصلي للرخصة.
- **GPL-3.0**: رخصة copyleft — أي عمل مشتق يُوزَّع يجب أن يُوزَّع هو نفسه تحت
  GPL-3.0 مع إتاحة كوده المصدري كاملاً.
- **النتيجة العملية**: كود GPL-3.0 لا يجوز نسخه إلى مشروع MIT؛ فالدمج يُلزم
  المشروع كله عند التوزيع بشروط GPL-3.0. أما **الأفكار والمفاهيم فليست محمية
  بحقوق النشر** — الاستفادة منها مسموحة دائماً بشرط التنفيذ بيد نظيفة
  (clean-room): كتابة كود manjaro-care من وصف وظيفي، دون نسخ أو اقتباس كودهم.
- manjaro-care يبقى MIT، وكل ما يأتي أدناه توصيف وظيفي فقط.

## خريطة التقابل: مفاهيم optimizerDuck على Manjaro Linux

أداة الأصل تعمل على Windows («62 تعديلاً في 7 فئات» + أدوات مدمجة). ما يلي
معادلها الوظيفي في عالم Manjaro، وحالتها في وحدات manjaro-care المعلنة
(جدول «الوحدات المتوفرة حالياً» في README):

| مفهوم optimizerDuck | المعادل على Manjaro | الحالة في manjaro-care |
|---|---|---|
| System Dashboard (CPU/RAM/GPU/الأقراص) | قراءة /proc و/sys وأدوات النظام | ✅ موجودة: `dashboard` + `system_info` |
| Startup Manager | إدخالات بدء التشغيل (XDG autostart وdesktop entries) | ✅ موجودة: `startup_manager` + `startup_impact` |
| Disk Cleanup (temp/cache/prefetch/thumbnails…) | pacman cache، journal، لقطات snapper، Flatpak القديمة | ✅ تغطية أوسع من الأصل: `one_click_maintenance` + `system_cleaner` + `pkg_cleanup` + `flatpak_cleanup` + `journal_vacuum` + `snapper_cleanup` |
| Bloatware Remover (تصنيف Safe/Caution) | إزالة حزم مع عرض ما سيتأثر | ✅ موجودة: `app_uninstaller` |
| Performance tweaks (power plan, priorities…) | zram/ananicy/swappiness وTRIM وجدولة I/O وsysctl | ✅ موجودة: `performance_optimizer` + `ram_booster` + `disk_optimizer` + `tcp_optimizer` |
| Security & Privacy (تعطيل تتبع/تلميحات) | حذف آثار النشاط وحماية الجدار الناري | ✅ موجودة: `privacy_guard` + `firewall_manager` + `file_shredder` |
| Scheduled Tasks (تصفح/تعطيل مهام Windows المجدولة) | systemd timers + cron jobs | ⬜ لا توجد وحدة مخصصة في الجدول المعلن — فكرة مرشحة |
| GPU tweaks (AMD/NVIDIA/Intel) | حالة المورّد (nvidia-smi وغيره) — الضبط يحتاج دراسة أمان | ⬜ فكرة مرشحة إخبارية أولاً (قراءة فقط) |
| تراجع آمن (Revert file) | dry-run إلزامي + لقطات قبل التحديث + حارس الإقلاع | ✅ تغطية أعمق: وضع المعاينة الجافة + `snapshot_before_update` + `boot_guard` بتراجع تلقائي |
| تصنيف مخاطر لكل تعديل | مستوى الحساسية لكل وحدة (آمن/متوسط/حساس) | ✅ موجودة |

## الحكم

1. **لا فجوة جوهرية**: ما يقدمه optimizerDuck على Windows مغطى في manjaro-care
   بوحدات قائمة، وغالباً بتغطية أعمق أماناً (dry-run أولًا، لقطات قبل التعديل،
   تصنيف حساسية، ورفض التنفيذ عند عدم اليقين في `kernel_cleanup`).
2. **فكرتان مرشحتان فقط** من هذه المقارنة، وكلتاهما تمر عبر مسار المشروع
   المعتاد (فرع + PR + اختبار محاكى كامل + بوابة مراجعة):
   - `task_scheduler_manager`: عرض وإدارة systemd timers وcron jobs — قراءة
     كاملة، وتعطيل/تفعيل مع معاينة وتصنيف أمان لكل مدخل.
   - `gpu_info` إخبارية: قراءة حالة بطاقة الرسوم من أدوات المورّد فقط، دون أي
     ضبط، قبل أي قرار أوسع.
3. **القيد الدائم**: بقاء manjaro-care MIT يعني عدم نسخ كود من optimizerDuck
   (GPL-3.0) أو أي مصدر copyleft آخر — الأفكار عبر توصيف وظيفي نظيف فقط.

## المصادر

- README الخاص بoptimizerDuck (System Optimizations: 62 تعديلاً في 7 فئات؛
  Built-in Tools) كما هو منشور 2026-12-20.
- رخصة optimizerDuck: GPL v3 (شارة المستودع وملف LICENSE)؛ API رجع
  NOASSERTION لنص ملف الرخصة، وشارة README تشير صراحة إلى GPL v3.
- رخصة manjaro-care: MIT (ملف LICENSE).
- سياق الطلب: المحادثة الاستشارية المشتركة أعلاه (نصها الوسطي لم يتاح عند
  التحقق بسبب حماية الوصول؛ الرسائل المتاحة كافية لتحديد النية).
