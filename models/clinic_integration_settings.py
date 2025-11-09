from odoo import models, fields


class GoogleCalendarIntegrationSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    google_calendar_client_id = fields.Char(
        string="Google Client ID",
        config_parameter='clinic_management_ai.google_calendar_client_id'
    )
    google_calendar_client_secret = fields.Char(
        string="Google Client Secret",
        config_parameter='clinic_management_ai.google_calendar_client_secret'
    )
    google_calendar_redirect_uri = fields.Char(
        string="Redirect URI",
        readonly=True,
        compute='_compute_redirect_uri'
    )

    def _compute_redirect_uri(self):
        base_url = self.env['ir.config_parameter'].sudo().get_param('web.base.url')
        for record in self:
            record.google_calendar_redirect_uri = f"{base_url}/google/calendar/callback"

    def action_connect_google_calendar(self):
        """Redirect user (current user) to Google OAuth authorization page."""
        base_url = self.env['ir.config_parameter'].sudo().get_param('web.base.url')
        client_id = self.env['ir.config_parameter'].sudo().get_param('clinic_management_ai.google_calendar_client_id')
        redirect_uri = f"{base_url}/google/calendar/callback"
        scope = "https://www.googleapis.com/auth/calendar.events"

        auth_url = (
            f"https://accounts.google.com/o/oauth2/auth?"
            f"response_type=code&client_id={client_id}"
            f"&redirect_uri={redirect_uri}"
            f"&scope={scope}&access_type=offline&prompt=consent"
            f"&state={self.env.user.id}"
        )

        return {
            'type': 'ir.actions.act_url',
            'url': auth_url,
            'target': 'new',
        }
