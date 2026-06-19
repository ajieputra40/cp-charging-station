from odoo import api, fields, models
from odoo.exceptions import ValidationError


class TroubleTicket(models.Model):
    _name = "idp.cm.ticket"
    _description = "Continental Power CP Trouble Ticket"
    _inherit = "idp.ticket.base"

    evidence_attachment_ids = fields.Many2many(
        "ir.attachment",
        "idp_cm_ticket_ir_attachment_rel",
        "ticket_id",
        "attachment_id",
        string="Evidence Photos",
        help="Upload photos from camera or gallery.",
    )
    item_line_ids = fields.One2many("idp.cm.ticket.item", "ticket_id")
    error_line_ids = fields.One2many("idp.cm.ticket.error.line", "ticket_id", string="Error Lines")
    part_record_ids = fields.One2many("idp.cm.part.record", "ticket_id", string="Part Records")
    parts_used_ids = fields.One2many("idp.cm.ticket.parts", "ticket_id", domain=[("part_type", "=", "used")])
    parts_returned_ids = fields.One2many("idp.cm.ticket.parts", "ticket_id", domain=[("part_type", "=", "returned")])

    _sql_constraints = [
        ("idp_cm_ticket_voms_ticket_no_uniq", "unique(voms_ticket_no)", "VOMS ticket number must be unique."),
        ("idp_cm_ticket_name_uniq", "unique(name)", "Ticket Number must be unique."),
    ]

class TroubleTicketItem(models.Model):
    _name = "idp.cm.ticket.item"
    _description = "Continental Power CP Trouble Ticket Item"
    _inherit = "idp.ticket.item.base"

    ticket_id = fields.Many2one("idp.cm.ticket", required=True, ondelete="cascade")


class TroubleTicketParts(models.Model):
    _name = "idp.cm.ticket.parts"
    _description = "Continental Power CP Trouble Ticket Parts"
    _inherit = "idp.ticket.parts.base"

    ticket_id = fields.Many2one("idp.cm.ticket", required=True, ondelete="cascade")


class TroubleTicketErrorLine(models.Model):
    _name = "idp.cm.ticket.error.line"
    _description = "Continental Power CP Trouble Ticket Error Line"

    ticket_id = fields.Many2one("idp.cm.ticket", required=True, ondelete="cascade")
    category_id = fields.Many2one("idp.cm.error.category", required=True)
    detail_id = fields.Many2one("idp.cm.error.detail", required=True)


class TroubleTicketAttachmentLimit(models.Model):
    _inherit = "idp.cm.ticket"

    @api.constrains("evidence_attachment_ids")
    def _check_evidence_attachment_limit(self):
        for rec in self:
            if len(rec.evidence_attachment_ids) > 10:
                raise ValidationError("Maximum evidence attachment allowed is 10 files.")
