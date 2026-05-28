from odoo import fields, models


class CmApiLog(models.Model):
    _name = "idp.cm.api.log"
    _description = "Continental Power CP API Log"
    _order = "create_date desc, id desc"

    name = fields.Char(default="New", readonly=True, copy=False)
    direction = fields.Selection(
        [("inbound", "Inbound"), ("outbound", "Outbound")],
        required=True,
        index=True,
    )
    api_type = fields.Selection(
        [("create_case", "Create Case"), ("evaluate_case", "Evaluate Case"), ("repair_case", "Repair Case")],
        required=True,
        index=True,
    )
    method = fields.Char()
    endpoint = fields.Char()
    http_status = fields.Integer()
    success = fields.Boolean(index=True)
    ticket_id = fields.Many2one("idp.cm.ticket", ondelete="set null")
    external_ticket_no = fields.Char()
    request_headers = fields.Text()
    request_payload = fields.Text()
    response_payload = fields.Text()
    error_message = fields.Text()

    def _sequence_code(self):
        return "idp.cm.api.log"

    def create(self, vals_list):
        if isinstance(vals_list, dict):
            vals_list = [vals_list]
        for vals in vals_list:
            if vals.get("name", "New") == "New":
                vals["name"] = self.env["ir.sequence"].next_by_code(self._sequence_code()) or "New"
        return super().create(vals_list)
