from odoo import api, fields, models

from ..utils import clean_phone_number, validate_phone_number


class ClinicPatient(models.Model):
    _name = "clinic.patient"
    _description = "Clinic Patient"
    _inherit = ["mail.thread", "mail.activity.mixin"]

    _sql_constraints = [
        (
            "unique_partner_id",
            "UNIQUE(partner_id)",
            "This patient is already used registered in the system!",
        ),
        (
            "unique_phone",
            "UNIQUE(phone)",
            "This phone number is already used by another patient!",
        ),
        (
            "unique_email",
            "UNIQUE(email)",
            "This email is already used by another patient!",
        ),
    ]

    name = fields.Char(string="Patient Name", required=True, tracking=True)
    phone = fields.Char(string="Phone", required=True, tracking=True)
    email = fields.Char(string="Email")
    notes = fields.Text(string="Notes")
    medical_history = fields.Text(
        string="Medical History", help="Enter the patient's medical history here."
    )

    branch_id = fields.Many2one(
        "clinic.branch", string="Clinic Branch", required=True, tracking=True
    )
    doctor_id = fields.Many2one(
        "clinic.doctor",
        string="Doctor",
        required=True,
        tracking=True,
        domain="[('active', '=', True)]",
    )
    partner_id = fields.Many2one(
        "res.partner", string="Linked Contact", readonly=True, invisible=True
    )

    @api.onchange("doctor_id")
    def _onchange_doctor_id(self):
        """Automatically set branch when doctor is selected."""
        if self.doctor_id:
            self.branch_id = self.doctor_id.branch_id.id
        else:
            self.branch_id = False

    @api.onchange("phone")
    def _onchange_phone(self):
        self.phone = clean_phone_number(self.phone)

    @api.constrains("phone")
    def _check_phone(self):
        for record in self:
            validate_phone_number(record.phone, self._fields["phone"].string)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if "phone" in vals:
                vals["phone"] = validate_phone_number(
                    vals.get("phone"), self._fields["phone"].string
                )

            if not vals.get("branch_id") and vals.get("doctor_id"):
                doctor = self.env["clinic.doctor"].browse(vals["doctor_id"])
                vals["branch_id"] = doctor.branch_id.id

            if not vals.get("partner_id"):
                partner = self.env["res.partner"].create(
                    {
                        "name": vals.get("name"),
                        "phone": vals.get("phone"),
                        "email": vals.get("email"),
                    }
                )
                vals["partner_id"] = partner.id
        return super().create(vals_list)

    def write(self, vals):
        if "phone" in vals:
            vals["phone"] = validate_phone_number(
                vals.get("phone"), self._fields["phone"].string
            )
        res = super().write(vals)
        if "phone" in vals or "name" in vals or "email" in vals:
            for record in self:
                if record.partner_id:
                    updates = {}
                    if "phone" in vals:
                        updates["phone"] = record.phone
                    if "name" in vals:
                        updates["name"] = record.name
                    if "email" in vals:
                        updates["email"] = record.email
                    if updates:
                        record.partner_id.write(updates)
        return res
