---
title: "WhatsApp Intake Sender"
description: "حقول نوع المستند WhatsApp Intake Sender وتخطيطه وصلاحياته."
editUrl: false
sidebar:
  label: "WhatsApp Intake Sender"
---

:::note
تُولَّد هذه الصفحة من الشيفرة المصدرية لـ CARD في كل عملية بناء. عدّل الشيفرة لا هذه الصفحة. وهي تتبع الفرع الرئيسي، فقد تصف تغييرات مدمجة لم تصدر بعد؛ راجع صفحة «ما الجديد».
:::

| | |
|---|---|
| النوع | مستند |
| الوحدة | Card |
| فتح في الواجهة | `/app/whatsapp-intake-sender` |


## الحقول

| التسمية | اسم الحقل | النوع | الخيارات / الربط | إلزامي |
|---|---|---|---|---|
| Phone | `phone` | Data |  | نعم |
| Person name | `person_name` | Data |  | نعم |
| مفعّل | `enabled` | Check |  |  |
| الشركة | `company` | Link | الشركة | نعم |
| Intake role | `intake_role` | Select | Diesel · Crusher Transport · Generator & Room Transport | نعم |


**Draft values**

| التسمية | اسم الحقل | النوع | الخيارات / الربط | إلزامي |
|---|---|---|---|---|
| المورد | `supplier` | Link | المورد |  |
| طريقة النقل | `transport_method` | Select | رأس تريلا · ونش · لوبد · سير ذاتي · Other |  |
| Company bears the cost on the destination project | `charge_destination_project` | Check |  |  |
| Review note | `review_note` | Small Text |  |  |
| Review user | `review_user` | Link | المستخدم |  |


**Transport amounts**

| التسمية | اسم الحقل | النوع | الخيارات / الربط | إلزامي |
|---|---|---|---|---|
| Rates | `rates` | Table | [WhatsApp Intake Rate](/card/ar/reference/doctypes/whatsapp-intake-rate/) |  |


## الجداول الفرعية

- [WhatsApp Intake Rate](/card/ar/reference/doctypes/whatsapp-intake-rate/)


## الصلاحيات

| الدور | الحقوق |
|---|---|
| مدير النظام | قراءة, كتابة, إنشاء, حذف, تقرير, تصدير, طباعة |
