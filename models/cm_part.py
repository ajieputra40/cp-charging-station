from odoo import api, fields, models


class CmMaterialCode(models.Model):
    _name = "idp.cm.material.code"
    _description = "Continental Power CP Material Code"
    _order = "code"

    code = fields.Char(required=True, index=True)
    name = fields.Char(string="Material Name (English)", required=True)
    chinese_name = fields.Char(string="Material Name (Chinese)")
    material_model = fields.Char(string="Material Model")
    note = fields.Char()
    active = fields.Boolean(default=True)

    _sql_constraints = [
        ("idp_cm_material_code_uniq", "unique(code)", "Material code must be unique."),
    ]

    def name_get(self):
        return [(rec.id, f"{rec.code} - {rec.name}") for rec in self]


class CmPartRecord(models.Model):
    _name = "idp.cm.part.record"
    _description = "Continental Power CP Part Record"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "request_date desc, id desc"

    name = fields.Char(default="New", readonly=True, copy=False, tracking=True)
    ticket_id = fields.Many2one("idp.cm.ticket", string="CM Ticket", required=True, ondelete="cascade", tracking=True)
    station_id = fields.Many2one("idp.cm.station", related="ticket_id.station_id", store=True, readonly=True)
    station_name = fields.Char(related="station_id.name", store=True, readonly=True)
    province_master_id = fields.Many2one("idp.cm.province", related="ticket_id.province_master_id", store=True, readonly=True)
    cluster_id = fields.Many2one("idp.cm.cluster", related="ticket_id.cluster_id", store=True, readonly=True)
    manager_id = fields.Many2one("res.users", related="ticket_id.manager_id", store=True, readonly=True)
    engineer_id = fields.Many2one("res.users", related="ticket_id.engineer_id", store=True, readonly=True)

    request_date = fields.Date(required=True, tracking=True)
    shipping_pickup_date = fields.Date(tracking=True)
    actual_arrive_date = fields.Date(tracking=True)
    installed_date = fields.Date(tracking=True)
    faulty_return_date = fields.Date(tracking=True)

    sn = fields.Char(string="SN", required=True, tracking=True)
    model = fields.Char(required=True, tracking=True)
    material_id = fields.Many2one("idp.cm.material.code", string="Material Code", required=True, tracking=True)
    material_code = fields.Char(related="material_id.code", store=True, readonly=True)
    material_name = fields.Char(related="material_id.name", store=True, readonly=True)
    quantity = fields.Float(default=1.0, required=True, tracking=True)
    vendor = fields.Char(tracking=True)

    state = fields.Selection([
        ("requested", "Requested"),
        ("shipped", "Shipped / Picked Up"),
        ("received", "Good Part Received"),
        ("installed", "Installed"),
        ("done", "Done"),
    ], default="requested", tracking=True, required=True)
    return_status = fields.Selection([
        ("ny", "Not Yet"),
        ("done", "Done"),
    ], default="ny", required=True, tracking=True)
    timeline = fields.Char(compute="_compute_timeline", store=True)
    note = fields.Text()

    used_part_line_id = fields.Many2one("idp.cm.ticket.parts", readonly=True, copy=False)
    returned_part_line_id = fields.Many2one("idp.cm.ticket.parts", readonly=True, copy=False)

    _sql_constraints = [
        ("idp_cm_part_record_name_uniq", "unique(name)", "Part record code must be unique."),
    ]

    @api.depends(
        "request_date",
        "shipping_pickup_date",
        "actual_arrive_date",
        "installed_date",
        "faulty_return_date",
        "state",
        "return_status",
    )
    def _compute_timeline(self):
        for rec in self:
            steps = []
            if rec.request_date:
                steps.append(f"Requested {rec.request_date.strftime('%d/%m/%y')}")
            if rec.shipping_pickup_date:
                steps.append(f"Pickup {rec.shipping_pickup_date.strftime('%d/%m/%y')}")
            if rec.actual_arrive_date:
                steps.append(f"Arrived {rec.actual_arrive_date.strftime('%d/%m/%y')}")
            if rec.installed_date:
                steps.append(f"Installed {rec.installed_date.strftime('%d/%m/%y')}")
            if rec.return_status == "done" and rec.faulty_return_date:
                steps.append(f"Returned {rec.faulty_return_date.strftime('%d/%m/%y')}")
            if not steps:
                steps.append(rec.state.title())
            rec.timeline = " -> ".join(steps)

    @api.onchange("ticket_id")
    def _onchange_ticket_id(self):
        for rec in self:
            item = rec.ticket_id.item_line_ids[:1]
            if rec.ticket_id and not rec.sn:
                rec.sn = item.product_serial or ""
            if rec.ticket_id and not rec.model:
                rec.model = item.model or ""

    @api.onchange("state")
    def _onchange_state(self):
        for rec in self:
            if rec.state == "shipped" and not rec.shipping_pickup_date:
                rec.shipping_pickup_date = fields.Date.context_today(rec)
            elif rec.state == "received" and not rec.actual_arrive_date:
                rec.actual_arrive_date = fields.Date.context_today(rec)
            elif rec.state in ("installed", "done") and not rec.installed_date:
                rec.installed_date = fields.Date.context_today(rec)

    @api.onchange("return_status")
    def _onchange_return_status(self):
        for rec in self:
            if rec.return_status == "done" and not rec.faulty_return_date:
                rec.faulty_return_date = fields.Date.context_today(rec)

    @api.model_create_multi
    def create(self, vals_list):
        vals_list = [self._apply_ticket_defaults(dict(vals)) for vals in vals_list]
        records = super().create(vals_list)
        for rec in records:
            if rec.name == "New":
                rec.name = rec._generate_code()
            rec._sync_ticket_part_lines()
        return records

    def write(self, vals):
        vals = self._apply_ticket_defaults(dict(vals))
        res = super().write(vals)
        for rec in self:
            if rec.name == "New" and rec.request_date and rec.sn:
                rec.name = rec._generate_code()
            rec._sync_ticket_part_lines()
        return res

    def unlink(self):
        for rec in self:
            if rec.used_part_line_id:
                rec.used_part_line_id.unlink()
            if rec.returned_part_line_id:
                rec.returned_part_line_id.unlink()
        return super().unlink()

    def action_mark_shipped(self):
        self.write({
            "state": "shipped",
            "shipping_pickup_date": fields.Date.context_today(self),
        })

    def action_mark_received(self):
        self.write({
            "state": "received",
            "actual_arrive_date": fields.Date.context_today(self),
        })

    def action_mark_installed(self):
        self.write({
            "state": "installed",
            "installed_date": fields.Date.context_today(self),
        })

    def action_mark_returned(self):
        self.write({
            "return_status": "done",
            "faulty_return_date": fields.Date.context_today(self),
            "state": "done" if self.state == "installed" else self.state,
        })

    def _apply_ticket_defaults(self, vals):
        ticket_id = vals.get("ticket_id")
        if not ticket_id:
            return vals
        ticket = self.env["idp.cm.ticket"].browse(ticket_id)
        item = ticket.item_line_ids[:1]
        if not vals.get("sn"):
            vals["sn"] = item.product_serial or False
        if not vals.get("model"):
            vals["model"] = item.model or False
        return vals

    def _generate_code(self):
        self.ensure_one()
        if not self.request_date or not self.sn:
            return "New"
        date_part = self.request_date.strftime("%y%m%d")
        sn_part = (self.sn or "").replace("/", "").replace(" ", "")[-8:] or "NOSN"
        prefix = f"PR-{date_part}-{sn_part}"
        existing_count = self.search_count([("name", "=like", f"{prefix}-%"), ("id", "!=", self.id)])
        return f"{prefix}-{existing_count + 1:02d}"

    def _sync_ticket_part_lines(self):
        TicketParts = self.env["idp.cm.ticket.parts"]
        for rec in self:
            if not rec.ticket_id or not rec.material_id:
                continue

            used_vals = {
                "ticket_id": rec.ticket_id.id,
                "part_type": "used",
                "code": rec.material_code,
                "name": rec.material_name,
                "quantity": rec.quantity,
            }
            returned_vals = {
                "ticket_id": rec.ticket_id.id,
                "part_type": "returned",
                "code": rec.material_code,
                "name": rec.material_name,
                "quantity": rec.quantity,
            }

            if rec.state in ("installed", "done"):
                if rec.used_part_line_id:
                    rec.used_part_line_id.write(used_vals)
                else:
                    rec.used_part_line_id = TicketParts.create(used_vals).id
            elif rec.used_part_line_id:
                rec.used_part_line_id.unlink()
                rec.used_part_line_id = False

            if rec.return_status == "done":
                if rec.returned_part_line_id:
                    rec.returned_part_line_id.write(returned_vals)
                else:
                    rec.returned_part_line_id = TicketParts.create(returned_vals).id
            elif rec.returned_part_line_id:
                rec.returned_part_line_id.unlink()
                rec.returned_part_line_id = False
