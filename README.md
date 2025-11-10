# Clinic Management AI

## Overview

`clinic_management_ai` is an Odoo 18.0 application designed to streamline daily operations for dental and clinical practices. The module centralizes doctor, patient, branch, and appointment data while providing smart automations such as calendar integration and rich reporting. Built on top of Odoo’s core models and mail framework, it complements existing CRM and Accounting flows without duplicating functionality.

![Clinic Management dashboard](static/description/1.png)

![Appointment workflows](static/description/2.png)

![Appointment reports](static/description/3.png)

## Key Features

- **Doctor Management**  
  Maintain a dedicated registry of doctors (`clinic.doctor`) linked to their contact partners. Each doctor record stores specialization, branch assignment, secretary, and contact details that stay synchronized with Odoo’s `res.partner`.

- **Patient Management**  
  Track patients (`clinic.patient`) together with their preferred doctor, contact data, insurance information, and clinic branch. Patients can be filtered by doctor to reduce booking mistakes.

- **Branch Network**  
  Configure multiple clinic branches (`clinic.branch`) with addresses, contact information, and Google Maps links. Branches feed into appointments and allow segmented reporting.

- **Appointment Lifecycle**  
  Schedule visits (`clinic.appointment`) with specialized treatment types, notes, and state management (`scheduled`, `done`, `cancelled`). Built-in constraints prevent double-booking for the same doctor and slot.

- **Google Calendar Integration**  
  Synchronize scheduled appointments with Google Calendar using OAuth credentials defined in the integration settings model (`clinic.integration.settings`). Appointments can be pushed to Google or removed automatically when marked as done/cancelled.

- **Done Appointments PDF Report**  
  Doctors can export a PDF summary of their completed appointments through a dedicated header button. The report includes patient, treatment, notes, and appointment time in an easy-to-read format.

- **Security & Access Control**  
  Custom security groups, record rules, and access rights ensure only authorized staff can view or update clinical data.

- **Mail & Activity Integration**  
  Leveraging `mail.thread` and `mail.activity.mixin` keeps chatter, notifications, and activities available on doctor and appointment records.

## Usage Flow

1. **Configure Branches & Doctors**  
   Create each clinic branch and doctor, linking doctors to partner contacts and branches. Assign secretaries where needed.

2. **Register Patients**  
   Add patient records, selecting the doctor and branch to ensure the booking domain is restricted correctly.

3. **Book Appointments**  
   Schedule appointments from the doctor, patient, or dedicated menu. The system auto-fills branch/doctor and validates overlapping slots.

4. **Sync with Google Calendar** (optional)  
   In integration settings, enter Google API credentials. The module syncs new or updated appointments and removes events when visits are completed or cancelled.

5. **Track Completion & Reporting**  
   Mark appointments as done. From a doctor form, click the **Done PDF** stat button to download a PDF of finished appointments for that doctor.

## Technical Notes

- Depends on `base`, `mail`, `contacts`, and `base_setup`.
- Data files include security definitions, menus, and views for core models and reports.
- Report templates are pure QWeb (`report_done_appointments_template`), invoked by the `clinic.doctor.action_print_done_appointments` method.
- Module is installable as a standalone health vertical solution or as part of a larger custom deployment.

## Installation & Upgrade

1. Copy the module to your Odoo addons path (`/Users/mustafa/Desktop/odoo/18/custom/clinic_management_ai`).
2. Update the app list and install **Clinic Management AI** from the Apps menu.
3. For code updates, restart Odoo and upgrade the module using `-u clinic_management_ai`.

## Future Improvements

- Add analytics dashboards (graph/pivot) scoped by branch or specialization.
- Extend reporting for cancelled appointments and revenue KPIs.
- Introduce patient reminders via email/SMS and deeper AI-driven scheduling suggestions.
