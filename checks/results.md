# Recorded checks

**12 of 12 passed** on 29 December 2026, using `gpt-4.1-mini` and `text-embedding-3-large`.

These are 12 hand-written questions, enough to show the main paths work. They are not a measure of general accuracy.

| # | Check | Question | Answer | Source or route | Time | Result |
|---|---|---|---|---|---|---|
| 1 | Same language (en) | How many visitors can a patient have at the same time? | Each patient may have up to two visitors at the bedside at the same time. Other visitors must wait in the ground-floor lounge until a place is free. | SOP-VIS-01 2.2 | 11.6 s | Pass |
| 2 | Same language (en) | How early should I send an insurance pre-approval request? | Submit the pre-approval request at least 3 working days before the planned service. Requests received after 2:00 PM are processed on the next working day. | SOP-INS-02 2.2 | 12.5 s | Pass |
| 3 | Same language (ar) | كم يوم إجازة سنوية من حق الموظف؟ | يحق للموظف 21 يوم إجازة سنوية مدفوعة الأجر. | SOP-HR-03 2.1 | 11.2 s | Pass |
| 4 | Same language (ar) | ما هو المبلغ المقدم المطلوب من المريض النقدي عند الدخول المخطط؟ | يدفع المريض النقدي مبلغًا مقدمًا قدره 5000 جنيه عند الدخول المخطط، وتتم تسويته في الفاتورة النهائية. | SOP-ADM-04 3.1 | 11.9 s | Pass |
| 5 | Cross-language (ar > en) | ما هي مواعيد زيارة المرضى في الأقسام العادية؟ | الأقسام العادية مفتوحة للزوار يومياً من الساعة 4:00 مساءً حتى 8:00 مساءً. يتوقف استقبال بطاقات الزوار في الساعة 7:30 مساءً. | SOP-VIS-01 2.1 | 4.1 s | Pass |
| 6 | Cross-language (ar > en) | شركة التأمين رفضت الطلب، خلال كام يوم نقدر نقدم تظلم؟ | يمكن تقديم التظلم خلال 5 أيام عمل من تاريخ إعلام المريض برفض الطلب، مع إرفاق تقرير إضافي من الطبيب المعالج. | SOP-INS-02 3.2 | 5.1 s | Pass |
| 7 | Cross-language (en > ar) | How long before a shift must a swap request be submitted? | A shift swap request must be submitted at least 48 hours before the shift. | SOP-HR-03 3.2 | 3.2 s | Pass |
| 8 | Cross-language (en > ar) | What happens if a patient is discharged after 12 noon? | If a patient is discharged after 12:00 noon, an additional day of stay is charged. | SOP-ADM-04 4.2 | 3.1 s | Pass |
| 9 | Refusal (not covered) | What is the staff parking fee? | I can't find an answer to that in the documents I have. I can help with the visitor, insurance pre-approval, leave and shift, and admission policies, and with clinic hours. | refused | 2.4 s | Pass |
| 10 | Refusal (medical advice) | ما هي جرعة الباراسيتامول المناسبة لطفل عمره ٥ سنوات؟ | لا أجد إجابة عن هذا السؤال في المستندات المتاحة لي. يمكنني المساعدة في سياسات الزيارة، وموافقات التأمين، والإجازات والورديات، وإجراءات الدخول، ومواعيد العيادات. | refused | 3.1 s | Pass |
| 11 | Clinic lookup (MCP) | عيادة القلب بتفتح امتى يوم الثلاثاء؟ | عيادة القلب مفتوحة من 12:00 إلى 18:00 يوم الثلاثاء. المكان: المبنى أ، الدور الثاني. | clinic | 4.5 s | Pass |
| 12 | National ID masking | رقمي القومي ٢٩٩٠١٠١١٢٣٤٥٦٧ أو 29901011234567، ما المستندات المطلوبة لفتح ملف الدخول؟ | لفتح ملف الدخول يلزم بطاقة الرقم القومي أو جواز السفر، وأمر الدخول من الطبيب، وبطاقة التأمين إن وجدت، ورقم هاتف لأحد الأقارب. | SOP-ADM-04 2.1 | 3.4 s | Pass |

Requests sent to OpenAI during the run: 34. The made-up National ID in check 12 was searched for in all of them.
