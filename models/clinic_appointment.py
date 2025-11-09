from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
import requests
import logging

from ..utils.google_calendar import compute_event_times

_logger = logging.getLogger(__name__)


class ClinicAppointment(models.Model):
    _name = "clinic.appointment"
    _description = "Clinic Appointment"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "appointment_date desc"

    name = fields.Char(
        string="Appointment Reference",
        readonly=True,
        copy=False,
        default=lambda self: _("New"),
    )

    appointment_date = fields.Datetime(
        string="Appointment Date & Time", required=True, tracking=True
    )

    treatment_type = fields.Selection(
        [
            ("checkup", "General Check-up"),
            ("cleaning", "Cleaning"),
            ("filling", "Filling"),
            ("root_canal", "Root Canal Treatment"),
            ("implant", "Implant"),
            ("orthodontic", "Orthodontic Treatment"),
            ("other", "Other"),
        ],
        string="Treatment Type",
        required=True,
        tracking=True,
    )

    notes = fields.Text(string="Notes")

    state = fields.Selection(
        [
            ("scheduled", "Scheduled"),
            ("done", "Done"),
            ("cancelled", "Cancelled"),
        ],
        string="Status",
        default="scheduled",
        tracking=True,
    )

    patient_id = fields.Many2one(
        "clinic.patient", string="Patient", required=True, tracking=True
    )

    doctor_id = fields.Many2one(
        "clinic.doctor",
        string="Doctor",
        required=True,
        tracking=True,
        domain="[('active', '=', True)]",
    )

    branch_id = fields.Many2one(
        "clinic.branch", string="Clinic Branch", required=True, tracking=True
    )

    google_event_id = fields.Char(string="Google Event ID", readonly=True)
    google_sync_status = fields.Selection(
        [
            ("pending", "Pending"),
            ("success", "Success"),
            ("failed", "Failed"),
        ],
        string="Google Sync Status",
        default="pending",
        readonly=True,
    )

    @api.onchange("doctor_id")
    def _onchange_doctor_id(self):
        """Automatically set branch and restrict patients."""
        if self.doctor_id:
            self.branch_id = self.doctor_id.branch_id.id
            return {"domain": {"patient_id": [("doctor_id", "=", self.doctor_id.id)]}}
        else:
            return {"domain": {"patient_id": []}}

    @api.onchange("patient_id")
    def _onchange_patient_id(self):
        """Set doctor and branch based on selected patient."""
        if self.patient_id:
            self.doctor_id = self.patient_id.doctor_id
            self.branch_id = self.patient_id.branch_id
        else:
            self.doctor_id = False
            self.branch_id = False

    @api.model_create_multi
    def create(self, vals_list):
        """Generate appointment name and auto-sync with Google Calendar."""
        for vals in vals_list:
            patient_id = vals.get("patient_id")
            if patient_id:
                patient = self.env["clinic.patient"].browse(patient_id)
                vals.setdefault("doctor_id", patient.doctor_id.id)
                vals.setdefault("branch_id", patient.branch_id.id)

        records = super().create(vals_list)
        for rec in records:
            if rec.patient_id and rec.appointment_date:
                formatted_date = fields.Datetime.context_timestamp(
                    rec, rec.appointment_date
                ).strftime("%d/%m/%Y %H:%M")
                rec.name = (
                    f"{rec.patient_id.name} - {rec.doctor_id.name} - {formatted_date}"
                )
            else:
                rec.name = "New"

            try:
                rec.sync_to_google_calendar()
            except Exception as e:
                _logger.exception("Google sync failed during create: %s", e)
        return records

    @api.constrains("appointment_date", "doctor_id")
    def _check_overlapping(self):
        """Prevent double booking for the same doctor at the same time."""
        for rec in self:
            overlapping = self.search(
                [
                    ("doctor_id", "=", rec.doctor_id.id),
                    ("id", "!=", rec.id),
                    ("appointment_date", "=", rec.appointment_date),
                    ("state", "=", "scheduled"),
                ]
            )
            if overlapping:
                raise ValidationError(
                    f"Doctor {rec.doctor_id.name} already has an appointment at this time!"
                )

    def _notify_user(self, title, message, notif_type="info"):
        """Notify the current user and return the standard notification action."""
        notify_map = {
            "success": "notify_success",
            "info": "notify_info",
            "warning": "notify_warning",
            "danger": "notify_warning",
        }
        method_name = notify_map.get(notif_type, "notify_info")
        notify_method = getattr(self.env.user, method_name, None)
        if notify_method:
            try:
                notify_method(message, title=title)
            except TypeError:
                notify_method(message)
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": title,
                "message": message,
                "sticky": False,
                "type": notif_type,
            },
        }

    def _get_google_access_token(self, force_refresh=False):
        """Return a valid Google access token, refreshing when necessary."""
        icp = self.env["ir.config_parameter"].sudo()
        if not force_refresh:
            access_token = icp.get_param(
                "clinic_management_ai.google_calendar_access_token"
            )
            if access_token:
                return access_token
        return self._refresh_google_access_token(icp)

    def _refresh_google_access_token(self, icp=None):
        """Refresh the Google access token using the stored refresh token."""
        icp = icp or self.env["ir.config_parameter"].sudo()
        refresh_token = icp.get_param(
            "clinic_management_ai.google_calendar_refresh_token"
        )
        client_id = icp.get_param("clinic_management_ai.google_calendar_client_id")
        client_secret = icp.get_param(
            "clinic_management_ai.google_calendar_client_secret"
        )

        if not refresh_token or not client_id or not client_secret:
            _logger.warning(
                "Cannot refresh Google token. Missing refresh token or client credentials."
            )
            return False

        token_url = "https://oauth2.googleapis.com/token"
        data = {
            "client_id": client_id,
            "client_secret": client_secret,
            "refresh_token": refresh_token,
            "grant_type": "refresh_token",
        }

        try:
            response = requests.post(token_url, data=data, timeout=10)
            response.raise_for_status()
            payload = response.json()
            access_token = payload.get("access_token")
            if not access_token:
                _logger.warning(
                    "Refresh token response did not include access token: %s", payload
                )
                return False

            icp.set_param(
                "clinic_management_ai.google_calendar_access_token", access_token
            )
            if payload.get("refresh_token"):
                icp.set_param(
                    "clinic_management_ai.google_calendar_refresh_token",
                    payload["refresh_token"],
                )
            if payload.get("expires_in"):
                icp.set_param(
                    "clinic_management_ai.google_calendar_token_expires_in",
                    payload["expires_in"],
                )
            _logger.info("Google access token refreshed successfully.")
            return access_token
        except Exception as exc:
            _logger.exception("Failed to refresh Google access token: %s", exc)
            return False

    def sync_to_google_calendar(self):
        """Send appointment details to Google Calendar via API."""
        access_token = self._get_google_access_token()

        if not access_token:
            _logger.warning(
                "No Google access token found. Connect Google Calendar first."
            )
            return self._notify_user(
                _("Google Calendar"),
                _(
                    "No Google access token found or it expired. Please reconnect Google Calendar."
                ),
                "warning",
            )

        already_synced = self.filtered(
            lambda rec: rec.google_sync_status == "success" and rec.google_event_id
        )
        to_sync = self - already_synced
        synced, failed = self.env["clinic.appointment"], self.env["clinic.appointment"]

        for rec in to_sync:
            tz_name = rec.env.context.get("tz") or rec.env.user.tz or "UTC"
            start_iso, end_iso, tz_name = compute_event_times(
                rec.appointment_date, duration_hours=1, user_tz=tz_name
            )

            event_data = {
                "summary": f"Appointment - {rec.patient_id.name}",
                "description": f"Doctor: {rec.doctor_id.name}\nTreatment: {rec.treatment_type}\nNotes: {rec.notes or ''}",
                "start": {
                    "dateTime": start_iso,
                    "timeZone": tz_name,
                },
                "end": {
                    "dateTime": end_iso,
                    "timeZone": tz_name,
                },
            }

            headers = {
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json",
            }

            url = "https://www.googleapis.com/calendar/v3/calendars/primary/events"

            for attempt in range(2):
                try:
                    response = requests.post(
                        url, json=event_data, headers=headers, timeout=10
                    )
                except Exception as exc:
                    rec.google_sync_status = "failed"
                    failed |= rec
                    _logger.exception("Error syncing to Google Calendar: %s", exc)
                    break

                if response.status_code in (200, 201):
                    event = response.json()
                    rec.google_event_id = event.get("id")
                    rec.google_sync_status = "success"
                    synced |= rec
                    _logger.info("Appointment synced to Google: %s", rec.name)
                    break

                if response.status_code == 401 and attempt == 0:
                    _logger.info(
                        "Access token invalid, attempting to refresh and retry."
                    )
                    access_token = self._get_google_access_token(force_refresh=True)
                    if not access_token:
                        rec.google_sync_status = "failed"
                        failed |= rec
                        _logger.warning(
                            "Could not refresh Google access token for appointment %s",
                            rec.name,
                        )
                        break
                    headers["Authorization"] = f"Bearer {access_token}"
                    continue

                rec.google_sync_status = "failed"
                failed |= rec
                _logger.warning("Google Calendar sync failed: %s", response.text)
                break
        if already_synced and not to_sync:
            return self._notify_user(
                _("Google Calendar"),
                _(
                    "All selected appointments are already synchronized with Google Calendar."
                ),
                "warning",
            )

        messages = []
        notif_type = "info"
        if synced:
            messages.append(
                _("Synced appointments: %s") % ", ".join(synced.mapped("name"))
            )
            notif_type = "success"
        if already_synced:
            messages.append(
                _("Already synced: %s") % ", ".join(already_synced.mapped("name"))
            )
            if notif_type != "danger":
                notif_type = "info"
        if failed:
            messages.append(
                _("Failed appointments: %s") % ", ".join(failed.mapped("name"))
            )
            notif_type = "danger"

        if not messages:
            messages.append(_("No appointments were synchronized."))

        return self._notify_user(_("Google Calendar"), "\n".join(messages), notif_type)

    def _delete_google_calendar_event(self):
        """Remove appointments from Google Calendar."""
        access_token = self._get_google_access_token()

        deleted = self.env["clinic.appointment"]
        failed = self.env["clinic.appointment"]
        skipped = self.filtered(lambda rec: not rec.google_event_id)

        if not access_token:
            _logger.warning(
                "No Google access token found. Cannot delete Google Calendar events."
            )
            has_token = False
            affected = self.filtered(lambda rec: rec.google_event_id)
            affected.write({"google_sync_status": "failed"})
            return deleted, failed | affected, skipped, has_token

        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        }

        for rec in self - skipped:
            url = (
                f"https://www.googleapis.com/calendar/v3/calendars/primary/events/"
                f"{rec.google_event_id}"
            )
            for attempt in range(2):
                try:
                    response = requests.delete(url, headers=headers, timeout=10)
                except Exception as exc:
                    rec.google_sync_status = "failed"
                    failed |= rec
                    _logger.exception(
                        "Error deleting Google Calendar event for %s: %s", rec.name, exc
                    )
                    break

                if response.status_code in (200, 204, 404):
                    rec.google_event_id = False
                    rec.google_sync_status = "pending"
                    deleted |= rec
                    _logger.info(
                        "Appointment removed from Google Calendar: %s", rec.name
                    )
                    break

                if response.status_code == 401 and attempt == 0:
                    _logger.info(
                        "Access token invalid while deleting event, refreshing."
                    )
                    access_token = self._get_google_access_token(force_refresh=True)
                    if not access_token:
                        rec.google_sync_status = "failed"
                        failed |= rec
                        _logger.warning(
                            "Could not refresh access token to delete event for %s",
                            rec.name,
                        )
                        break
                    headers["Authorization"] = f"Bearer {access_token}"
                    continue

                rec.google_sync_status = "failed"
                failed |= rec
                _logger.warning(
                    "Could not delete Google event for %s: %s",
                    rec.name,
                    response.text,
                )
                break

        return deleted, failed, skipped, True

    def action_mark_done(self):
        """Mark appointment as done."""
        invalid = self.filtered(lambda rec: rec.state != "scheduled")
        if invalid:
            raise UserError(
                _("Only scheduled appointments can be marked as done: %s")
                % ", ".join(invalid.mapped("name"))
            )
        deleted, failed, skipped, has_token = self._delete_google_calendar_event()
        for rec in self:
            rec.state = "done"

        messages = []
        notif_type = "info"
        if not has_token:
            messages.append(
                _(
                    "Google access token is missing. Events could not be removed. Please reconnect Google Calendar."
                )
            )
            notif_type = "warning"
        else:
            if deleted:
                messages.append(
                    _("Completed appointments removed from Google Calendar: %s")
                    % ", ".join(deleted.mapped("name"))
                )
                notif_type = "success"
            if skipped:
                messages.append(
                    _("No Google event to remove for: %s")
                    % ", ".join(skipped.mapped("name"))
                )
            if failed:
                messages.append(
                    _("Failed to remove Google events for: %s")
                    % ", ".join(failed.mapped("name"))
                )
                notif_type = "danger"

        if messages:
            action = self._notify_user(
                _("Google Calendar"), "\n".join(messages), notif_type
            )
            action["params"]["next"] = {"type": "ir.actions.client", "tag": "reload"}
            return action
        return {"type": "ir.actions.client", "tag": "reload"}

    def action_cancel(self):
        """Cancel appointment."""
        invalid = self.filtered(lambda rec: rec.state != "scheduled")
        if invalid:
            raise UserError(
                _("Only scheduled appointments can be cancelled: %s")
                % ", ".join(invalid.mapped("name"))
            )
        deleted, failed, skipped, has_token = self._delete_google_calendar_event()
        for rec in self:
            rec.state = "cancelled"

        messages = []
        notif_type = "info"
        if not has_token:
            messages.append(
                _(
                    "Google access token is missing. Events could not be removed. Please reconnect Google Calendar."
                )
            )
            notif_type = "warning"
        else:
            if deleted:
                messages.append(
                    _("Cancelled Google events: %s") % ", ".join(deleted.mapped("name"))
                )
                notif_type = "success"
            if skipped:
                messages.append(
                    _("No Google event to cancel for: %s")
                    % ", ".join(skipped.mapped("name"))
                )
            if failed:
                messages.append(
                    _("Failed to cancel Google events: %s")
                    % ", ".join(failed.mapped("name"))
                )
                notif_type = "danger"

        if messages:
            action = self._notify_user(
                _("Google Calendar"), "\n".join(messages), notif_type
            )
            action["params"]["next"] = {"type": "ir.actions.client", "tag": "reload"}
            return action
        return {"type": "ir.actions.client", "tag": "reload"}

    def action_reset_to_scheduled(self):
        """Reset appointment back to scheduled."""
        invalid = self.filtered(lambda rec: rec.state == "scheduled")
        if invalid:
            raise UserError(
                _("Only done or cancelled appointments can be reset: %s")
                % ", ".join(invalid.mapped("name"))
            )
        for rec in self:
            rec.state = "scheduled"
        action = self.sync_to_google_calendar()
        action["params"]["next"] = {"type": "ir.actions.client", "tag": "reload"}
        return action
