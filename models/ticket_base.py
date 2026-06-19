import json
import logging
from datetime import timedelta
import hashlib
import hmac

import requests

from odoo import _, api, fields, models
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


class IdpTicketBase(models.AbstractModel):
    _name = "idp.ticket.base"
    _description = "IDP Ticket Base"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "id desc"

    name = fields.Char(default="New", readonly=True, copy=False, tracking=True)
    voms_ticket_no = fields.Char(required=True, tracking=True, index=True)
    partner_ref_voucher_id = fields.Char(required=True, tracking=True)

    station_id = fields.Many2one("idp.cm.station", required=True, tracking=True)
    cluster_id = fields.Many2one("idp.cm.cluster", required=True, tracking=True)
    cm_activity_type_id = fields.Many2one(
        "idp.cm.activity.type",
        required=True,
        tracking=True,
        default=lambda self: self._default_activity_type_id(),
    )
    province_master_id = fields.Many2one("idp.cm.province", string="Province", required=True, tracking=True)

    order_note = fields.Text()
    technician_notes = fields.Text(tracking=True)
    expected_delivery_date = fields.Datetime()
    sla_target_hours = fields.Float(default=12.0, readonly=True, tracking=True)
    customer_name = fields.Char()
    province_id = fields.Char()
    district_id = fields.Char()
    ward_id = fields.Char()
    address = fields.Char(required=True)
    phone_number = fields.Char()

    occurrence_time = fields.Datetime()
    severity = fields.Selection(
        [
            ("low", "Low"),
            ("medium", "Medium"),
            ("high", "High"),
            ("critical", "Critical"),
        ],
        default="low",
        tracking=True,
    )
    occurrence_frequency = fields.Char()
    need_appointment = fields.Boolean()

    error_code = fields.Char()
    error_name = fields.Char()

    manager_id = fields.Many2one("res.users", string="Cluster Manager", tracking=True)
    engineer_id = fields.Many2one("res.users", string="Engineer", tracking=True)
    assigned_date = fields.Datetime(readonly=True)
    accepted_date = fields.Datetime(readonly=True)
    accept_latitude = fields.Float(digits=(16, 6), tracking=True)
    accept_longitude = fields.Float(digits=(16, 6), tracking=True)
    submit_latitude = fields.Float(digits=(16, 6), tracking=True)
    submit_longitude = fields.Float(digits=(16, 6), tracking=True)

    handling_type = fields.Selection([
        ("ONSITE", "Onsite"),
        ("ONNSITE", "Onsite (Legacy)"),
        ("REMOTE", "Remote"),
    ])
    repair_category = fields.Selection([
        ("WARRANTY_REPAIR", "Warranty Repair"),
        ("PAID_SERVICE_REPAIR", "Paid Service Repair"),
        ("REPLACEMENT_RETURN", "Replacement / Return"),
    ])
    image_path = fields.Text(help="One URL per line.")
    errors_json = fields.Text(help="JSON array for VOMS errors payload.")
    handling_code_json = fields.Text(help="JSON array for VOMS handlingCode payload.")
    handling_action_ids = fields.Many2many(
        "idp.cm.handling.action",
        "idp_cm_ticket_handling_action_rel",
        "ticket_id",
        "handling_action_id",
        string="Handling Actions",
    )
    error_description = fields.Text()
    repair_description = fields.Text()
    operator_staff_comments = fields.Selection([
        ("WARRANTY_EXPIRED", "Warranty Expired"),
        ("EXTERNAL_INTERVENTION", "External Intervention"),
        ("INCORRECT_INSTALLATION", "Incorrect Installation"),
        ("MISUSE_NOT_AS_INSTRUCTED", "Misuse Not As Instructed"),
        ("NATURAL_DISASTER_WEATHER", "Natural Disaster Weather"),
    ])

    quality_assess_type_id = fields.Selection([
        ("19", "Closed"),
        ("20", "Reopened"),
        ("201", "Repairing"),
    ], tracking=True)
    evaluation_note = fields.Text()
    evaluation_notification = fields.Char()
    evaluation_date = fields.Datetime(readonly=True)
    completed_date = fields.Datetime(readonly=True)

    state = fields.Selection([
        ("new", "New"),
        ("assigned", "Assigned"),
        ("accepted", "Accepted"),
        ("repairing", "Repairing"),
        ("completed", "Completed"),
        ("closed", "Closed"),
        ("cancelled", "Cancelled"),
    ], default="new", tracking=True)

    voms_sync_done = fields.Boolean(readonly=True)
    voms_sync_date = fields.Datetime(readonly=True)
    voms_sync_response = fields.Text(readonly=True)
    mttr_hours = fields.Float(compute="_compute_mttr_hours", store=True, readonly=True)
    eta_variance_hours = fields.Float(compute="_compute_eta_variance_hours", store=True, readonly=True)
    avg_eta_hours = fields.Float(compute="_compute_avg_eta_hours", readonly=True)
    sla_status = fields.Selection(
        [
            ("no_deadline", "No SLA"),
            ("on_track", "On Track"),
            ("warning", "Near Due"),
            ("overdue", "Overdue"),
            ("met", "SLA Met"),
            ("breached", "SLA Breached"),
            ("cancelled", "Cancelled"),
        ],
        compute="_compute_sla_fields",
        store=True,
        readonly=True,
    )
    sla_remaining_hours = fields.Float(compute="_compute_sla_fields", store=True, readonly=True)
    sla_display = fields.Char(compute="_compute_sla_fields", readonly=True)

    @api.model
    def _default_activity_code(self):
        return "CM"

    @api.model
    def _sequence_code(self):
        return "idp.cm.ticket"

    @api.model
    def _sequence_code_for_activity(self, activity_code):
        # Use one global sequence so the last number is always incrementing
        # regardless of activity type.
        return self._sequence_code()

    @api.model
    def _default_activity_type_id(self):
        activity = self.env["idp.cm.activity.type"].search([("code", "=", self._default_activity_code())], limit=1)
        if not activity:
            activity = self.env["idp.cm.activity.type"].search([], limit=1)
        return activity.id

    @api.onchange("station_id")
    def _onchange_station_id(self):
        for rec in self:
            station = rec.station_id
            if not station:
                rec.cluster_id = False
                rec.province_master_id = False
                rec.manager_id = False
                return

            rec.cluster_id = station.cluster_id
            rec.province_master_id = station.province_master_id
            rec.manager_id = station.cluster_id.manager_user_id

    @api.onchange("province_master_id")
    def _onchange_province_master_id(self):
        for rec in self:
            if rec.station_id:
                continue
            rec.cluster_id = rec.province_master_id.cluster_id
            rec.manager_id = rec.cluster_id.manager_user_id

    @api.depends("expected_delivery_date", "state", "completed_date")
    def _compute_sla_fields(self):
        now = fields.Datetime.now()
        warning_hours = 4.0
        for rec in self:
            rec.sla_remaining_hours = 0.0
            if not rec.expected_delivery_date:
                rec.sla_status = "no_deadline"
                rec.sla_display = _("No SLA deadline")
                continue

            deadline = rec.expected_delivery_date
            reference_dt = rec.completed_date if rec.state in ("completed", "closed") and rec.completed_date else now
            delta_hours = (deadline - reference_dt).total_seconds() / 3600.0
            rec.sla_remaining_hours = delta_hours

            if rec.state == "cancelled":
                rec.sla_status = "cancelled"
                rec.sla_display = _("Cancelled")
            elif rec.state in ("completed", "closed"):
                if delta_hours >= 0:
                    rec.sla_status = "met"
                    rec.sla_display = _("Completed on time (%.1f h early)") % delta_hours
                else:
                    rec.sla_status = "breached"
                    rec.sla_display = _("Completed %.1f h late") % abs(delta_hours)
            elif delta_hours < 0:
                rec.sla_status = "overdue"
                rec.sla_display = _("Overdue by %.1f h") % abs(delta_hours)
            elif delta_hours <= warning_hours:
                rec.sla_status = "warning"
                rec.sla_display = _("%.1f h remaining") % delta_hours
            else:
                rec.sla_status = "on_track"
                rec.sla_display = _("%.1f h remaining") % delta_hours

    @api.depends("occurrence_time", "completed_date", "state", "assigned_date", "accepted_date", "create_date")
    def _compute_mttr_hours(self):
        for rec in self:
            rec.mttr_hours = 0.0
            if rec.state not in ("completed", "closed") or not rec.completed_date:
                continue
            start_dt = rec.occurrence_time or rec.accepted_date or rec.assigned_date or rec.create_date
            if not start_dt:
                continue
            rec.mttr_hours = max(0.0, (rec.completed_date - start_dt).total_seconds() / 3600.0)

    @api.depends("expected_delivery_date", "completed_date", "state")
    def _compute_eta_variance_hours(self):
        now = fields.Datetime.now()
        for rec in self:
            rec.eta_variance_hours = 0.0
            if not rec.expected_delivery_date:
                continue
            end_dt = rec.completed_date if rec.state in ("completed", "closed") and rec.completed_date else now
            rec.eta_variance_hours = (end_dt - rec.expected_delivery_date).total_seconds() / 3600.0

    def _compute_avg_eta_hours(self):
        completed = self.search([
            ("state", "in", ["completed", "closed"]),
            ("expected_delivery_date", "!=", False),
            ("completed_date", "!=", False),
        ])
        if not completed:
            avg = 0.0
        else:
            vals = completed.mapped("eta_variance_hours")
            avg = sum(vals) / len(vals) if vals else 0.0
        for rec in self:
            rec.avg_eta_hours = avg

    @api.onchange("occurrence_time")
    def _onchange_occurrence_time_set_sla_deadline(self):
        for rec in self:
            if rec.occurrence_time:
                rec.expected_delivery_date = rec.occurrence_time + timedelta(hours=12)

    @api.constrains("occurrence_time", "expected_delivery_date", "state")
    def _check_sla_target_12h(self):
        for rec in self:
            if rec.state in ("completed", "closed", "cancelled"):
                continue
            if not rec.occurrence_time or not rec.expected_delivery_date:
                continue
            delta_hours = (rec.expected_delivery_date - rec.occurrence_time).total_seconds() / 3600.0
            if delta_hours < 0.0 or delta_hours > 12.0:
                raise UserError(_("SLA target must be between 0 and 12 hours from occurrence time."))

    def _notification_partner_ids(self, users):
        return users.mapped("partner_id").filtered(lambda p: p and p.active)

    def _todo_activity_type_id(self):
        return self.env.ref("mail.mail_activity_data_todo").id

    def _schedule_todo_activities(self, users, summary, note):
        activity_type_id = self._todo_activity_type_id()
        for rec in self:
            for user in users.filtered(lambda u: u and u.active):
                existing = self.env["mail.activity"].search([
                    ("res_model", "=", rec._name),
                    ("res_id", "=", rec.id),
                    ("user_id", "=", user.id),
                    ("summary", "=", summary),
                ], limit=1)
                if existing:
                    continue
                self.env["mail.activity"].create({
                    "activity_type_id": activity_type_id,
                    "res_model_id": self.env["ir.model"]._get_id(rec._name),
                    "res_id": rec.id,
                    "user_id": user.id,
                    "summary": summary,
                    "note": note,
                    "date_deadline": fields.Date.context_today(rec),
                })

    def _clear_todo_activities(self, users, summaries=None):
        for rec in self:
            domain = [
                ("res_model", "=", rec._name),
                ("res_id", "=", rec.id),
                ("user_id", "in", users.ids),
            ]
            if summaries:
                domain.append(("summary", "in", summaries))
            self.env["mail.activity"].search(domain).unlink()

    def _notify_users(self, users, subject, detail_lines=None):
        partners = self._notification_partner_ids(users)
        if not partners:
            return
        detail_lines = detail_lines or []
        for rec in self:
            body_lines = [
                "<strong>%s</strong>" % subject,
                _("Ticket: %s") % rec.name,
                _("Activity Type: %s") % (rec.cm_activity_type_id.display_name or "-"),
                _("Station: %s") % (rec.station_id.display_name or "-"),
                _("State: %s") % (dict(rec._fields["state"].selection).get(rec.state, rec.state or "-")),
            ]
            if rec.expected_delivery_date:
                body_lines.append(_("SLA Deadline: %s") % fields.Datetime.to_string(rec.expected_delivery_date))
            body_lines.extend(detail_lines)
            rec.message_post(
                body="<br/>".join(body_lines),
                partner_ids=partners.ids,
                message_type="notification",
                subtype_xmlid="mail.mt_comment",
            )

    def _notify_new_ticket(self):
        for rec in self:
            recipients = rec.manager_id | self.env.ref("idp_charging_station.group_idp_cm_admin").users
            rec._notify_users(
                recipients,
                _("New trouble ticket created"),
                detail_lines=[_("Please review and assign an engineer.")],
            )
            rec._schedule_todo_activities(
                recipients,
                _("New trouble ticket requires assignment"),
                _("Please review ticket %s and assign an engineer.") % rec.name,
            )

    def _notify_engineer_assigned(self):
        for rec in self:
            if rec.manager_id:
                rec._clear_todo_activities(
                    rec.manager_id | self.env.ref("idp_charging_station.group_idp_cm_admin").users,
                    summaries=[_("New trouble ticket requires assignment")],
                )
            rec._notify_users(
                rec.engineer_id,
                _("You have been assigned a trouble ticket"),
                detail_lines=[_("Please review the ticket and start handling.")],
            )
            rec._schedule_todo_activities(
                rec.engineer_id,
                _("New assigned trouble ticket"),
                _("Please review and handle ticket %s.") % rec.name,
            )

    def _notify_waiting_admin_review(self):
        for rec in self:
            rec._clear_todo_activities(
                rec.engineer_id,
                summaries=[_("New assigned trouble ticket")],
            )
            recipients = rec.manager_id | self.env.ref("idp_charging_station.group_idp_cm_admin").users
            rec._notify_users(
                recipients,
                _("Trouble ticket is waiting for admin review"),
                detail_lines=[_("Engineer has submitted the handling result for review.")],
            )
            rec._schedule_todo_activities(
                recipients,
                _("Trouble ticket waiting admin review"),
                _("Please review submitted handling result for ticket %s.") % rec.name,
            )

    @api.model
    def get_menu_badges(self):
        user = self.env.user
        counts = {}
        if user.has_group("idp_charging_station.group_idp_cm_manager") or user.has_group("idp_charging_station.group_idp_cm_admin"):
            counts["idp_charging_station.menu_idp_cm_root"] = self.search_count([("state", "=", "new")])
        if user.has_group("idp_charging_station.group_idp_cm_engineer"):
            counts["idp_charging_station.menu_idp_cm_engineer_root"] = self.search_count([
                ("state", "=", "assigned"),
                ("engineer_id", "=", user.id),
            ])
        return counts

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("station_id") and not vals.get("cluster_id"):
                station = self.env["idp.cm.station"].browse(vals["station_id"])
                vals["cluster_id"] = station.cluster_id.id
            if vals.get("station_id") and not vals.get("province_master_id"):
                station = self.env["idp.cm.station"].browse(vals["station_id"])
                vals["province_master_id"] = station.province_master_id.id
            if vals.get("province_master_id") and not vals.get("cluster_id"):
                province = self.env["idp.cm.province"].browse(vals["province_master_id"])
                vals["cluster_id"] = province.cluster_id.id
            if vals.get("cluster_id") and not vals.get("manager_id"):
                cluster = self.env["idp.cm.cluster"].browse(vals["cluster_id"])
                vals["manager_id"] = cluster.manager_user_id.id
            if not vals.get("cm_activity_type_id"):
                vals["cm_activity_type_id"] = self._default_activity_type_id()

            if vals.get("name", "New") == "New":
                cluster_code = "00"
                province_code = "UNK"
                activity_code = (self._default_activity_code() or "GEN").strip().upper()
                if vals.get("cluster_id"):
                    cluster_code = self.env["idp.cm.cluster"].browse(vals["cluster_id"]).code or "00"
                if vals.get("province_master_id"):
                    province_code = self.env["idp.cm.province"].browse(vals["province_master_id"]).code or "UNK"
                if vals.get("cm_activity_type_id"):
                    activity_code = (
                        self.env["idp.cm.activity.type"].browse(vals["cm_activity_type_id"]).code
                        or activity_code
                    ).strip().upper()
                seq = self.env["ir.sequence"].next_by_code(self._sequence_code_for_activity(activity_code)) or "0001"
                seq = str(seq).zfill(4)[-4:]
                date_code = fields.Date.context_today(self).strftime("%y%m%d")
                vals["name"] = f"{date_code}-{activity_code}-{province_code}-{cluster_code}-{seq}"

            # Strict SLA target: max 12h from occurrence_time.
            # If deadline is missing or invalid, enforce to +12h.
            occ = vals.get("occurrence_time")
            eta = vals.get("expected_delivery_date")
            if occ:
                if not eta:
                    vals["expected_delivery_date"] = occ + timedelta(hours=12)
                else:
                    diff = (eta - occ).total_seconds() / 3600.0
                    if diff > 12.0:
                        vals["expected_delivery_date"] = occ + timedelta(hours=12)
        records = super().create(vals_list)
        records._notify_new_ticket()
        return records

    def write(self, vals):
        # Closed state can only be set by VOMS inbound evaluate API.
        if vals.get("state") == "closed" and not self.env.context.get("allow_voms_close_state"):
            raise UserError(_("Closed state can only be updated from VOMS API."))
        tracked_states_before = {rec.id: rec.state for rec in self}
        result = super().write(vals)

        # Auto sync state transitions to VOMS /repair-cases.
        if (
            "state" in vals
            and not self.env.context.get("skip_voms_sync_on_state_change")
            and not self.env.context.get("from_voms_inbound")
        ):
            to_sync = self.filtered(
                lambda r: tracked_states_before.get(r.id) != r.state
                and r.state in ("assigned", "accepted", "repairing", "completed")
            )
            if to_sync:
                to_sync.action_push_update_to_voms()

        return result

    def action_assign_engineer(self):
        for rec in self:
            if not rec.engineer_id:
                raise UserError(_("Please set engineer first."))
            rec.write({"state": "assigned", "assigned_date": fields.Datetime.now()})
            rec._notify_engineer_assigned()

    def _validate_location_required(self, latitude_field, longitude_field, label):
        for rec in self:
            latitude = rec[latitude_field]
            longitude = rec[longitude_field]
            if latitude is False or longitude is False:
                raise UserError(_("Please fill %s latitude and longitude first.") % label)

    def _open_map_url(self, latitude, longitude, label):
        if latitude is False or longitude is False:
            raise UserError(_("Please fill %s latitude and longitude first.") % label)
        return {
            "type": "ir.actions.act_url",
            "url": "https://www.google.com/maps?q=%s,%s" % (latitude, longitude),
            "target": "new",
        }

    def action_engineer_accept(self):
        self._validate_location_required("accept_latitude", "accept_longitude", _("accept ticket location"))
        self.write({"state": "accepted", "accepted_date": fields.Datetime.now()})

    def action_capture_accept_and_accept(self):
        self.ensure_one()
        return {
            "type": "ir.actions.client",
            "tag": "idp_cm_capture_geolocation",
            "params": {
                "model": self._name,
                "res_id": self.id,
                "latitude_field": "accept_latitude",
                "longitude_field": "accept_longitude",
                "label": _("accept ticket location"),
                "next_method": "action_engineer_accept",
            },
        }

    def action_open_accept_map(self):
        self.ensure_one()
        return self._open_map_url(self.accept_latitude, self.accept_longitude, _("accept ticket location"))

    def action_capture_accept_location(self):
        self.ensure_one()
        return {
            "type": "ir.actions.client",
            "tag": "idp_cm_capture_geolocation",
            "params": {
                "model": self._name,
                "res_id": self.id,
                "latitude_field": "accept_latitude",
                "longitude_field": "accept_longitude",
                "label": _("accept ticket location"),
            },
        }

    def _validate_handling_and_repair_completion(self):
        for rec in self:
            missing_fields = []
            field_labels = {
                "handling_type": _("Handling Type"),
                "repair_category": _("Repair Category"),
                "error_description": _("Error Description"),
                "repair_description": _("Repair Description"),
                "operator_staff_comments": _("Operator Staff Comments"),
            }
            for field_name, label in field_labels.items():
                if not rec[field_name]:
                    missing_fields.append(label)

            attachment_count = len(rec.evidence_attachment_ids)
            if attachment_count < 1:
                missing_fields.append(_("At least 1 evidence attachment"))
            if attachment_count > 10:
                raise UserError(_("Maximum evidence attachment allowed is 10 files."))

            if rec.errors_json and not rec._safe_json_array(rec.errors_json):
                raise UserError(_("Errors JSON must be a valid JSON array and cannot be empty."))
            if rec.handling_code_json and not rec._safe_json_array(rec.handling_code_json):
                raise UserError(_("Handling Code JSON must be a valid JSON array and cannot be empty."))
            if not rec.handling_action_ids and not rec._safe_json_array(rec.handling_code_json):
                missing_fields.append(_("At least 1 Handling Action"))

            if missing_fields:
                raise UserError(
                    _("Please complete all required fields in Handling & Repair before submitting to Admin:\n- %s")
                    % "\n- ".join(missing_fields)
                )

    def action_submit_admin(self):
        self._validate_location_required("submit_latitude", "submit_longitude", _("submit ticket location"))
        self._validate_handling_and_repair_completion()
        self.write({"state": "repairing"})
        self._notify_waiting_admin_review()

    def action_capture_submit_and_submit(self):
        self.ensure_one()
        action = self.action_capture_submit_location()
        action.setdefault("params", {})
        action["params"]["next_method"] = "action_submit_admin"
        return action

    def action_open_submit_map(self):
        self.ensure_one()
        return self._open_map_url(self.submit_latitude, self.submit_longitude, _("submit ticket location"))

    def action_capture_submit_location(self):
        self.ensure_one()
        return {
            "type": "ir.actions.client",
            "tag": "idp_cm_capture_geolocation",
            "params": {
                "model": self._name,
                "res_id": self.id,
                "latitude_field": "submit_latitude",
                "longitude_field": "submit_longitude",
                "label": _("submit ticket location"),
            },
        }

    def action_admin_complete(self):
        for rec in self:
            recipients = rec.manager_id | rec.engineer_id | self.env.ref("idp_charging_station.group_idp_cm_admin").users
            rec._clear_todo_activities(
                recipients,
                summaries=[
                    _("New trouble ticket requires assignment"),
                    _("New assigned trouble ticket"),
                    _("Trouble ticket waiting admin review"),
                ],
            )
        self.write({"state": "completed", "completed_date": fields.Datetime.now()})

    def action_cancel(self):
        for rec in self:
            recipients = rec.manager_id | rec.engineer_id | self.env.ref("idp_charging_station.group_idp_cm_admin").users
            rec._clear_todo_activities(
                recipients,
                summaries=[
                    _("New trouble ticket requires assignment"),
                    _("New assigned trouble ticket"),
                    _("Trouble ticket waiting admin review"),
                ],
            )
        self.write({"state": "cancelled"})

    def _safe_json_array(self, raw_text):
        if not raw_text:
            return []
        try:
            parsed = json.loads(raw_text)
            return parsed if isinstance(parsed, list) else []
        except Exception:
            return []

    def _image_urls(self):
        if not self.image_path:
            return []
        return [x.strip() for x in self.image_path.splitlines() if x.strip()]

    def _attachment_urls(self):
        self.ensure_one()
        base_url = (self.env["ir.config_parameter"].sudo().get_param("web.base.url", "") or "").rstrip("/")
        urls = []
        for att in self.evidence_attachment_ids.filtered(lambda a: (a.mimetype or "").startswith("image/")):
            att = att.sudo()
            token = self._evidence_file_token(att.id)
            urls.append(f"{base_url}/idp/cm/v1/evidence/{att.id}?token={token}")
        return urls

    def _evidence_file_token(self, attachment_id):
        secret = (
            self.env["ir.config_parameter"].sudo().get_param("idp_cm.file_url_secret")
            or self.env["ir.config_parameter"].sudo().get_param("database.secret")
            or "idp-cm-default-secret"
        )
        payload = f"idp_cm_evidence:{attachment_id}".encode("utf-8")
        return hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()

    def _voms_update_payload(self):
        self.ensure_one()
        image_urls = self._image_urls() + self._attachment_urls()
        valid_errors = []
        # Primary source: structured error lines from ticket
        if hasattr(self, "error_line_ids") and self.error_line_ids:
            for line in self.error_line_ids:
                grp = (line.category_id.code or "").strip()
                det = (line.detail_id.code or "").strip()
                if grp:
                    valid_errors.append({"group": grp, "detail": det})
        # Fallback source: manual JSON
        if not valid_errors:
            raw_errors = self._safe_json_array(self.errors_json)
            normalized_errors = []
            for err in raw_errors:
                if isinstance(err, dict):
                    normalized_errors.append({
                        "group": (err.get("group") or err.get("groups") or "").strip(),
                        "detail": (err.get("detail") or "").strip(),
                    })
            valid_errors = [x for x in normalized_errors if x.get("group")]

        raw_handling_type = (self.handling_type or "").strip().upper()
        handling_type_map = {
            "ONNSITE": "ONSITE",
            "ONSITE": "ONSITE",
            "REMOTE": "REMOTE",
        }
        handling_type = handling_type_map.get(raw_handling_type, "")

        status_map = {
            "assigned": "ASSIGNED",
            "accepted": "ACCEPTED",
            "repairing": "REPAIRING",
            "completed": "COMPLETED",
            "closed": "CLOSED",
        }
        payload = {
            "dmxCaseId": self.name,
            "handlingType": handling_type,
            "repairCategory": self.repair_category or "",
            "errors": valid_errors,
            "handlingCode": [x.code for x in self.handling_action_ids if x.code] or self._safe_json_array(self.handling_code_json),
            "errorDescription": self.error_description or "",
            "repairDescription": self.repair_description or "",
            "status": status_map.get(self.state, "ASSIGNED"),
            "operatorStaffComments": self.operator_staff_comments or "",
            "partsUsed": [
                {"code": x.code, "name": x.name, "quantity": x.quantity}
                for x in self.parts_used_ids
            ],
            "partsReturned": [
                {"code": x.code, "name": x.name, "quantity": x.quantity}
                for x in self.parts_returned_ids
            ],
        }
        if image_urls:
            payload["imagePath"] = image_urls
        return payload

    def action_push_update_to_voms(self):
        for rec in self:
            base_url = self.env["ir.config_parameter"].sudo().get_param("idp_cm.voms_base_url")
            partner_code = self.env["ir.config_parameter"].sudo().get_param("idp_cm.voms_partner_code")
            basic_token = self.env["ir.config_parameter"].sudo().get_param("idp_cm.voms_basic_token")
            if not base_url or not partner_code or not basic_token:
                raise UserError(_("Missing VOMS config params: idp_cm.voms_base_url, idp_cm.voms_partner_code, idp_cm.voms_basic_token"))

            url = f"{base_url.rstrip('/')}/charging-asia/api/v1/sea/ID/partner/{partner_code}/repair-cases"
            payload = rec._voms_update_payload()
            status = payload.get("status")
            handling_type = payload.get("handlingType")
            if status == "COMPLETED":
                if handling_type not in ("ONSITE", "REMOTE"):
                    raise UserError(_("Handling Type must be ONSITE or REMOTE before syncing to VOMS."))
                if not payload.get("errors"):
                    raise UserError(_("Please fill Errors JSON with at least one error object containing 'group' before syncing to VOMS."))
            elif status in ("ACCEPTED", "REPAIRING") and handling_type not in ("ONSITE", "REMOTE"):
                # For non-final handling statuses, allow sync with safe default.
                payload["handlingType"] = "ONSITE"
            headers = {
                "Authorization": f"Basic {basic_token}",
                "Content-Type": "application/json",
            }
            try:
                resp = requests.patch(url, headers=headers, json=payload, timeout=60)
                rec.write({
                    "voms_sync_done": resp.ok,
                    "voms_sync_date": fields.Datetime.now(),
                    "voms_sync_response": resp.text,
                })
                self.env["idp.cm.api.log"].sudo().create({
                    "direction": "outbound",
                    "api_type": "repair_case",
                    "method": "PATCH",
                    "endpoint": url,
                    "http_status": resp.status_code,
                    "success": bool(resp.ok),
                    "ticket_id": rec.id,
                    "external_ticket_no": rec.voms_ticket_no,
                    "request_headers": json.dumps({"Content-Type": "application/json", "Authorization": "Basic ******"}),
                    "request_payload": json.dumps(payload, ensure_ascii=False),
                    "response_payload": resp.text,
                })
                if not resp.ok:
                    raise UserError(rec._format_voms_error(resp.text))
            except Exception as exc:
                _logger.exception("Failed push update to VOMS for ticket %s", rec.name)
                self.env["idp.cm.api.log"].sudo().create({
                    "direction": "outbound",
                    "api_type": "repair_case",
                    "method": "PATCH",
                    "endpoint": url,
                    "http_status": 0,
                    "success": False,
                    "ticket_id": rec.id,
                    "external_ticket_no": rec.voms_ticket_no,
                    "request_headers": json.dumps({"Content-Type": "application/json", "Authorization": "Basic ******"}),
                    "request_payload": json.dumps(payload, ensure_ascii=False),
                    "error_message": str(exc),
                })
                raise UserError(_("Failed to sync update to VOMS.\n%s") % rec._format_voms_error(str(exc)))

    def _format_voms_error(self, raw_message):
        message = raw_message or ""
        try:
            data = json.loads(raw_message)
            if isinstance(data, dict):
                err = data.get("error_payload", {}).get("error", {})
                detail_msg = err.get("message") or data.get("error") or raw_message
                request_id = data.get("error_payload", {}).get("requestId") or data.get("requestId")
                if request_id:
                    return _("%s\nRequest ID: %s") % (detail_msg, request_id)
                return detail_msg
        except Exception:
            pass
        return message


class IdpTicketItemBase(models.AbstractModel):
    _name = "idp.ticket.item.base"
    _description = "IDP Ticket Item Base"

    product_type = fields.Char(required=True)
    product_type_name = fields.Char()
    product_serial = fields.Char()
    quantity = fields.Integer(default=1, required=True)
    model = fields.Char()


class IdpTicketPartsBase(models.AbstractModel):
    _name = "idp.ticket.parts.base"
    _description = "IDP Ticket Parts Base"

    part_type = fields.Selection([("used", "Used"), ("returned", "Returned")], required=True)
    code = fields.Char(required=True)
    name = fields.Char(required=True)
    quantity = fields.Float(default=1.0)
