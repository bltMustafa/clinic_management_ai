from odoo import models, fields, api, _
from odoo.exceptions import UserError


class ClinicPayment(models.Model):
    _inherit = "account.payment"

    appointment_id = fields.Many2one(
        "clinic.appointment",
        string="Appointment",
        ondelete="cascade",
        tracking=True,
        domain="[('state','=','done')]",
    )

    patient_id = fields.Many2one(
        "clinic.patient",
        string="Patient",
        required=True,
        tracking=True,
        domain="[('partner_id','!=',False)]",
    )

    partner_id = fields.Many2one(
        "res.partner",
        string="Customer",
        domain=lambda self: [("id", "in", self._get_clinic_patient_partner_ids())],
        required=True,
    )

    doctor_id = fields.Many2one(
        "clinic.doctor",
        string="Doctor",
        tracking=True,
    )

    branch_id = fields.Many2one(
        "clinic.branch",
        string="Clinic Branch",
        tracking=True,
    )

    treatment_type = fields.Selection(
        related="appointment_id.treatment_type",
        string="Treatment Type",
        store=True,
        readonly=True,
    )

    clinic_note = fields.Text(
        string="Clinic Notes",
        help="Additional comments or notes about this payment.",
    )

    invoice_id = fields.Many2one(
        "account.move",
        string="Related Invoice",
        readonly=True,
        copy=False,
    )

    @api.onchange("partner_id")
    def _onchange_partner_id(self):
        """Partner seçilince bağlı hastayı otomatik getir."""
        if self.partner_id:
            patient = self.env["clinic.patient"].search(
                [("partner_id", "=", self.partner_id.id)], limit=1
            )
            if patient:
                self.patient_id = patient.id
                self.doctor_id = patient.doctor_id.id
                self.branch_id = patient.branch_id.id

                # Domain güncellemesi
                return {
                    "domain": {
                        "appointment_id": [
                            ("state", "=", "done"),
                            ("patient_id", "=", patient.id),
                        ]
                    }
                }
            else:
                self.patient_id = False
                self.doctor_id = False
                self.branch_id = False
                return {"domain": {"appointment_id": [("id", "=", 0)]}}

    @api.onchange("appointment_id")
    def _onchange_appointment_id(self):
        """Randevu seçilince diğer alanları günceller."""
        if self.appointment_id:
            self.patient_id = self.appointment_id.patient_id.id
            self.doctor_id = self.appointment_id.doctor_id.id
            self.branch_id = self.appointment_id.branch_id.id

    @api.model
    def create_from_appointment(self, appointment):
        if not appointment.patient_id.partner_id:
            raise UserError(_("The patient is not linked to a partner record."))

        return self.create(
            {
                "appointment_id": appointment.id,
                "patient_id": appointment.patient_id.id,
                "doctor_id": appointment.doctor_id.id,
                "branch_id": appointment.branch_id.id,
                "amount": 0.0,
                "payment_type": "inbound",
                "partner_type": "customer",
                "partner_id": appointment.patient_id.partner_id.id,
                "ref": f"Payment for {appointment.name}",
            }
        )

    @api.model
    def _get_clinic_patient_partner_ids(self):
        """Return only partners linked to clinic patients"""
        return self.env["clinic.patient"].search([]).mapped("partner_id.id")

    def action_post(self):
        res = super().action_post()
        for rec in self:
            if rec.appointment_id and not rec.invoice_id:
                invoice = rec._create_invoice()
                rec.invoice_id = invoice.id
                rec.message_post(
                    body=_("Invoice %s created automatically.") % invoice.name
                )
        return res

    def _create_invoice(self):
        self.ensure_one()
        partner = self.patient_id.partner_id
        if not partner:
            raise UserError(_("This patient is not linked to a partner record."))

        move = self.env["account.move"].create(
            {
                "move_type": "out_invoice",
                "partner_id": partner.id,
                "invoice_date": fields.Date.today(),
                "invoice_origin": self.appointment_id.name or "Clinic Service",
                "invoice_line_ids": [
                    (
                        0,
                        0,
                        {
                            "name": f"Clinic Service - {self.treatment_type or 'Treatment'}",
                            "quantity": 1,
                            "price_unit": self.amount,
                            "tax_ids": [],
                        },
                    )
                ],
            }
        )
        move.action_post()
        return move

    def name_get(self):
        result = []
        for rec in self:
            label = f"{rec.name or 'Payment'}"
            if rec.patient_id:
                label += f" - {rec.patient_id.name}"
            if rec.amount:
                label += f" ({rec.amount}₺)"
            result.append((rec.id, label))
        return result
