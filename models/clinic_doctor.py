from odoo import models, fields, api


class ClinicDoctor(models.Model):
    _name = "clinic.doctor"
    _description = "Clinic Doctor"
    _inherit = ["mail.thread", "mail.activity.mixin"]

    _sql_constraints = [
        (
            "unique_partner_id",
            "UNIQUE(partner_id)",
            "This doctor is already used in another record! Each doctor can only be selected once.",
        ),
        (
            "unique_secretary_id",
            "UNIQUE(secretary_id)",
            "This secretary is already assigned to another doctor! Each secretary can only work for one doctor.",
        ),
    ]

    name = fields.Char(compute="_compute_name", store=True)
    partner_id = fields.Many2one(
        "res.partner",
        string="Doctor Contact",
        required=True,
        help="Link to the contact record of this doctor.",
        tracking=True,
    )

    specialization = fields.Selection(
        [
            ("general", "General Dentist"),
            ("orthodontist", "Orthodontist"),
            ("endodontist", "Endodontist"),
            ("implant", "Implant Specialist"),
            ("pediatric", "Pediatric Dentist"),
        ],
        string="Specialization",
        required=True,
        tracking=True,
    )

    branch_id = fields.Many2one(
        "clinic.branch", string="Clinic Branch", required=True, tracking=True
    )

    secretary_id = fields.Many2one(
        "res.partner",
        string="Assigned Secretary",
        help="Secretary assigned to assist this doctor.",
        tracking=True,
    )

    phone = fields.Char(
        related="partner_id.phone", string="Phone", store=True, readonly=True
    )
    email = fields.Char(
        related="partner_id.email", string="Email", store=True, readonly=True
    )
    street = fields.Char(
        related="partner_id.street", string="Street", store=True, readonly=True
    )
    city = fields.Char(
        related="partner_id.city", string="City", store=True, readonly=True
    )
    active = fields.Boolean(
        string="Active Doctor",
        default=True,
        help="If unchecked, this doctor will be archived and hidden from selection lists.",
    )
    secretary_phone = fields.Char(
        related="secretary_id.phone", string="Phone", store=True, readonly=True
    )
    secretary_email = fields.Char(
        related="secretary_id.email", string="Email", store=True, readonly=True
    )
    secretary_mobile = fields.Char(
        related="secretary_id.mobile", string="Mobile", store=True, readonly=True
    )

    appointments_ids = fields.One2many(
        "clinic.appointment", "doctor_id", string="Appointments", readonly=True
    )

    appointments_count = fields.Integer(
        string="Total Appointments", compute="_compute_appointments_count", store=True
    )

    @api.depends("appointments_ids")
    def _compute_appointments_count(self):
        for rec in self:
            rec.appointments_count = len(rec.appointments_ids)

    @api.depends("partner_id")
    def _compute_name(self):
        for rec in self:
            rec.name = rec.partner_id.name

    def action_view_appointments(self):
        self.ensure_one()
        return {
            "name": f"{self.name} - Appointments",
            "type": "ir.actions.act_window",
            "res_model": "clinic.appointment",
            "view_mode": "list,form",
            "domain": [("doctor_id", "=", self.id)],
        }

    def action_print_done_appointments(self):
        self.ensure_one()
        return self.env.ref(
            "clinic_management_ai.report_done_appointments_action"
        ).report_action(self)
