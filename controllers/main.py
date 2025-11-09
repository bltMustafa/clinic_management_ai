from odoo import http
from odoo.http import request
import requests
import logging
import os
from dotenv import load_dotenv

_logger = logging.getLogger(__name__)

load_dotenv()

GOOGLE_OAUTH2_TOKEN_URL = os.getenv("GOOGLE_OAUTH2_TOKEN_URL")
print(f"GOOGLE_OAUTH2_TOKEN_URL: >>>>>>>> {GOOGLE_OAUTH2_TOKEN_URL}")


class GoogleCalendarController(http.Controller):

    @http.route("/google/calendar/callback", type="http", auth="user", csrf=False)
    def google_calendar_callback(self, **kwargs):
        code = kwargs.get("code")
        if not code:
            return "<h2> No authorization code returned from Google.</h2>"

        client_id = (
            request.env["ir.config_parameter"]
            .sudo()
            .get_param("clinic_management_ai.google_calendar_client_id")
        )
        client_secret = (
            request.env["ir.config_parameter"]
            .sudo()
            .get_param("clinic_management_ai.google_calendar_client_secret")
        )
        base_url = request.env["ir.config_parameter"].sudo().get_param("web.base.url")
        redirect_uri = f"{base_url}/google/calendar/callback"

        token_url = GOOGLE_OAUTH2_TOKEN_URL
        data = {
            "code": code,
            "client_id": client_id,
            "client_secret": client_secret,
            "redirect_uri": redirect_uri,
            "grant_type": "authorization_code",
        }

        _logger.info(f"Requesting Google access token for user {request.env.user.name}")

        try:
            resp = requests.post(token_url, data=data, timeout=10)
            resp.raise_for_status()
            token_data = resp.json()

            if "access_token" not in token_data:
                return f"<h2>Google did not return an access token: {token_data}</h2>"

            icp = request.env["ir.config_parameter"].sudo()
            icp.set_param(
                "clinic_management_ai.google_calendar_access_token",
                token_data.get("access_token"),
            )
            icp.set_param(
                "clinic_management_ai.google_calendar_refresh_token",
                token_data.get("refresh_token"),
            )
            icp.set_param(
                "clinic_management_ai.google_calendar_token_expires_in",
                token_data.get("expires_in"),
            )

            _logger.info(" >>>>>> Google Calendar OAuth successful!")

            return """
                <h2>Google Calendar successfully connected!</h2>
                <p>You can now sync your appointments automatically.</p>
                <a href="/web" style="font-weight:bold; color:#714B67;">Return to Odoo</a>
            """

        except Exception as e:
            _logger.exception("Google OAuth Error")
            return f"<h2>>>>>>> Error during token exchange: {e}</h2>"
