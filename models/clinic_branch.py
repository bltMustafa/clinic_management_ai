from odoo import api, fields, models

from ..utils import clean_phone_number, validate_phone_number


class ClinicBranch(models.Model):
    _name = "clinic.branch"
    _description = "Clinic Branch"
    _inherit = ["mail.thread", "mail.activity.mixin"]

    name = fields.Char(string="Branch Name", required=True)
    city = fields.Char(string="City", required=True)
    phone_number = fields.Char(string="Phone Number", required=True)
    manager_id = fields.Many2one("res.users", string="Manager", required=True)
    description = fields.Text(string="Description")

    doctor_ids = fields.One2many("clinic.doctor", "branch_id", string="Doctors")
    patient_ids = fields.One2many("clinic.patient", "branch_id", string="Patients")
    appointment_ids = fields.One2many(
        "clinic.appointment", "branch_id", string="Appointments"
    )

    doctor_count = fields.Integer(compute="_compute_counts", store=True)
    patient_count = fields.Integer(compute="_compute_counts", store=True)
    appointment_count = fields.Integer(compute="_compute_counts", store=True)

    @api.constrains("phone_number")
    def _check_phone_number(self):
        for record in self:
            validate_phone_number(
                record.phone_number, self._fields["phone_number"].string
            )

    @api.onchange("manager_id")
    def _onchange_manager_id(self):
        if self.manager_id and self.manager_id.partner_id:
            self.phone_number = clean_phone_number(self.manager_id.partner_id.phone)
        else:
            self.phone_number = False

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if "phone_number" in vals:
                vals["phone_number"] = validate_phone_number(
                    vals.get("phone_number"), self._fields["phone_number"].string
                )
        return super().create(vals_list)

    def write(self, vals):
        if "phone_number" in vals:
            vals["phone_number"] = validate_phone_number(
                vals.get("phone_number"), self._fields["phone_number"].string
            )
        return super().write(vals)

    @api.depends("doctor_ids", "patient_ids", "appointment_ids")
    def _compute_counts(self):
        for rec in self:
            rec.doctor_count = len(rec.doctor_ids)
            rec.patient_count = len(rec.patient_ids)
            rec.appointment_count = len(rec.appointment_ids)

    def action_view_patients(self):
        self.ensure_one()
        return {
            "name": f"{self.name} - Patients",
            "type": "ir.actions.act_window",
            "res_model": "clinic.patient",
            "view_mode": "list,form",
            "domain": [("branch_id", "=", self.id)],
            "context": {"default_branch_id": self.id},
        }

    def action_view_appointments(self):
        self.ensure_one()
        return {
            "name": f"{self.name} - Appointments",
            "type": "ir.actions.act_window",
            "res_model": "clinic.appointment",
            "view_mode": "list,form",
            "domain": [("branch_id", "=", self.id)],
            "context": {"default_branch_id": self.id},
        }
