import json
import logging
from datetime import datetime
import hashlib
import hmac
from psycopg2 import IntegrityError

from odoo import http
from odoo.http import request

_logger = logging.getLogger(__name__)


class IdpCmApiController(http.Controller):

    def _file_token_secret(self):
        param = request.env["ir.config_parameter"].sudo()
        return (
            param.get_param("idp_cm.file_url_secret")
            or param.get_param("database.secret")
            or "idp-cm-default-secret"
        )

    def _file_token(self, attachment_id):
        secret = self._file_token_secret().encode("utf-8")
        payload = f"idp_cm_evidence:{attachment_id}".encode("utf-8")
        return hmac.new(secret, payload, hashlib.sha256).hexdigest()

    def _is_authorized(self):
        expected = request.env["ir.config_parameter"].sudo().get_param("idp_cm.inbound_api_key")
        if not expected:
            return False, None
        auth = request.httprequest.headers.get("Authorization", "")
        api_key = auth.strip()
        if auth.startswith("Bearer "):
            api_key = auth.replace("Bearer ", "", 1).strip()
        return api_key == expected, None

    def _json_response(self, status=200, payload=None):
        body = json.dumps(payload or {})
        return request.make_response(body, headers=[("Content-Type", "application/json")], status=status)

    def _partner_create_case_response(self, is_error, status_id, detail, result_object=None, http_status=200):
        payload = {
            "IsError": is_error,
            "StatusID": status_id,
            "Message": "Create order fail" if is_error else "Create order success",
            "MessageDetail": detail,
            "ResultObject": result_object,
        }
        return self._json_response(http_status, payload)

    def _partner_evaluate_case_response(self, is_error, detail, http_status=200):
        payload = {
            "IsError": is_error,
            "Message": "Update case fail" if is_error else "Update case success",
            "MessageDetail": detail,
        }
        return self._json_response(http_status, payload)

    def _parse_dt(self, value):
        if not value:
            return False
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00")).replace(tzinfo=None)
        except Exception:
            return False

    def _create_api_log(self, values):
        request.env["idp.cm.api.log"].sudo().create(values)

    @http.route(["/api/v1/cases", "/idp/cm/v1/tickets"], type="http", auth="public", methods=["POST"], csrf=False)
    def create_ticket_from_voms(self, **kwargs):
        is_ok, _user_id = self._is_authorized()
        raw_payload = request.httprequest.data.decode("utf-8") or "{}"
        endpoint = request.httprequest.path
        auth_header = request.httprequest.headers.get("Authorization", "")
        if not is_ok:
            self._create_api_log({
                "direction": "inbound",
                "api_type": "create_case",
                "method": "POST",
                "endpoint": endpoint,
                "http_status": 401,
                "success": False,
                "request_headers": json.dumps({"Authorization": auth_header}),
                "request_payload": raw_payload,
                "error_message": "Unauthorized",
            })
            return self._partner_create_case_response(
                True,
                401,
                "Unauthorized",
                result_object=None,
                http_status=401,
            )

        try:
            payload = json.loads(raw_payload)
            station_partner_id = payload.get("StationPartnerID")
            voms_ticket_no = payload.get("PartnerRefVoucherID")
            address = payload.get("Address")

            if not station_partner_id or not voms_ticket_no or not address:
                return self._partner_create_case_response(
                    True,
                    400,
                    "Missing required fields: StationPartnerID, PartnerRefVoucherID, Address",
                    result_object=None,
                    http_status=400,
                )

            Station = request.env["idp.cm.station"].sudo()
            Ticket = request.env["idp.cm.ticket"].sudo()
            Activity = request.env["idp.cm.activity.type"].sudo()

            station = Station.search([("station_partner_id", "=", station_partner_id)], limit=1)
            if not station:
                return self._partner_create_case_response(
                    True,
                    401,
                    "StationPartnerID: not_found",
                    result_object=None,
                    http_status=401,
                )

            item_vals = []
            for line in payload.get("ItemProductList") or []:
                item_vals.append((0, 0, {
                    "product_type": line.get("ProductType"),
                    "product_type_name": line.get("ProductTypeName"),
                    "product_serial": line.get("ProductSerial"),
                    "quantity": line.get("Quantity") or 1,
                    "model": line.get("Model"),
                }))

            need_appointment_raw = payload.get("NeedAppointment")
            if isinstance(need_appointment_raw, str):
                need_appointment = need_appointment_raw.strip().lower() in ("1", "true", "y", "yes")
            else:
                need_appointment = bool(need_appointment_raw)

            severity = (payload.get("Severity") or "low").lower()
            if severity not in ("low", "medium", "high", "critical"):
                severity = "low"

            activity = Activity.search([("code", "=", "CM")], limit=1) or Activity.search([], limit=1)

            vals = {
                "voms_ticket_no": voms_ticket_no,
                "partner_ref_voucher_id": voms_ticket_no,
                "station_id": station.id,
                "cluster_id": station.cluster_id.id,
                "cm_activity_type_id": activity.id if activity else False,
                "province_master_id": station.province_master_id.id,
                "manager_id": station.cluster_id.manager_user_id.id,
                "order_note": payload.get("OrderNote"),
                "technician_notes": payload.get("TechnicianNotes") or payload.get("technicianNotes"),
                "expected_delivery_date": self._parse_dt(payload.get("ExpectedDeliveryDate")),
                "customer_name": payload.get("CustomerName"),
                "province_id": payload.get("ProvinceID"),
                "district_id": payload.get("DistrictID"),
                "ward_id": payload.get("WardID"),
                "address": payload.get("Address"),
                "phone_number": payload.get("PhoneNumber"),
                "occurrence_time": self._parse_dt(payload.get("OccurrenceTime")),
                "severity": severity,
                "occurrence_frequency": payload.get("OccurrenceFrequency"),
                "need_appointment": need_appointment,
                "error_code": payload.get("ErrorCode"),
                "error_name": payload.get("ErrorName"),
            }
            existing = Ticket.search([("voms_ticket_no", "=", voms_ticket_no)], limit=1)
            if existing:
                # Update existing ticket when duplicate PartnerRefVoucherID comes from VOMS.
                # Replace product lines with latest payload snapshot.
                vals["item_line_ids"] = [(5, 0, 0)] + item_vals
                existing.write(vals)
                ticket = existing
                result_detail = "Update order success: %s" % (ticket.name or "")
            else:
                vals["item_line_ids"] = item_vals
                try:
                    ticket = Ticket.create(vals)
                    result_detail = "Create order success: %s" % (ticket.name or "")
                except IntegrityError:
                    # Concurrent duplicate request: recover by updating the just-created row.
                    request.env.cr.rollback()
                    ticket = Ticket.search([("voms_ticket_no", "=", voms_ticket_no)], limit=1)
                    if not ticket:
                        raise
                    vals["item_line_ids"] = [(5, 0, 0)] + item_vals
                    ticket.write(vals)
                    result_detail = "Update order success: %s" % (ticket.name or "")
            self._create_api_log({
                "direction": "inbound",
                "api_type": "create_case",
                "method": "POST",
                "endpoint": endpoint,
                "http_status": 200,
                "success": True,
                "ticket_id": ticket.id,
                "external_ticket_no": voms_ticket_no,
                "request_headers": json.dumps({"Authorization": auth_header}),
                "request_payload": raw_payload,
                "response_payload": json.dumps({"ticket_name": ticket.name}),
            })
            return self._partner_create_case_response(
                False,
                0,
                result_detail,
                result_object=ticket.name,
                http_status=200,
            )
        except Exception as exc:
            request.env.cr.rollback()
            _logger.exception("Failed creating CM ticket from VOMS payload")
            self._create_api_log({
                "direction": "inbound",
                "api_type": "create_case",
                "method": "POST",
                "endpoint": endpoint,
                "http_status": 500,
                "success": False,
                "external_ticket_no": voms_ticket_no if "voms_ticket_no" in locals() else False,
                "request_headers": json.dumps({"Authorization": auth_header}),
                "request_payload": raw_payload,
                "error_message": str(exc),
            })
            return self._partner_create_case_response(
                True,
                500,
                str(exc),
                result_object=None,
                http_status=500,
            )

    @http.route(["/api/v1/cases/_evaluate", "/idp/cm/v1/tickets/evaluate"], type="http", auth="public", methods=["PATCH"], csrf=False)
    def evaluate_ticket_from_voms(self, **kwargs):
        is_ok, _user_id = self._is_authorized()
        raw_payload = request.httprequest.data.decode("utf-8") or "{}"
        endpoint = request.httprequest.path
        auth_header = request.httprequest.headers.get("Authorization", "")
        if not is_ok:
            self._create_api_log({
                "direction": "inbound",
                "api_type": "evaluate_case",
                "method": "PATCH",
                "endpoint": endpoint,
                "http_status": 401,
                "success": False,
                "request_headers": json.dumps({"Authorization": auth_header}),
                "request_payload": raw_payload,
                "error_message": "Unauthorized",
            })
            return self._partner_evaluate_case_response(True, "Unauthorized", http_status=401)

        try:
            payload = json.loads(raw_payload)
            shipment_order_id = payload.get("ShipmentOrderID")
            quality = payload.get("QualityAssessTypeID")
            if not shipment_order_id or not quality:
                return self._partner_evaluate_case_response(
                    True,
                    "Missing required fields: ShipmentOrderID, QualityAssessTypeID",
                    http_status=400,
                )

            # ticket = request.env["idp.cm.ticket"].sudo().search([
            #     ("voms_ticket_no", "=", shipment_order_id)
            # ], limit=1)
            ticket = request.env["idp.cm.ticket"].sudo().search([
                ("name", "=", shipment_order_id)
            ], limit=1)
            if not ticket:
                return self._partner_evaluate_case_response(
                    True,
                    "RepairCase with mwgCaseId=%s not found" % shipment_order_id,
                    http_status=404,
                )

            vals = {
                "quality_assess_type_id": str(quality),
                "evaluation_note": payload.get("Note"),
                "evaluation_notification": payload.get("Notification"),
                "evaluation_date": datetime.now(),
            }
            if str(quality) == "19":
                vals["state"] = "closed"
                if not ticket.completed_date:
                    vals["completed_date"] = datetime.now()
            elif str(quality) == "20":
                vals["state"] = "assigned"
            elif str(quality) == "201":
                vals["state"] = "repairing"

            ticket.with_context(
                allow_voms_close_state=True,
                from_voms_inbound=True,
                skip_voms_sync_on_state_change=True,
            ).write(vals)
            self._create_api_log({
                "direction": "inbound",
                "api_type": "evaluate_case",
                "method": "PATCH",
                "endpoint": endpoint,
                "http_status": 200,
                "success": True,
                "ticket_id": ticket.id,
                "external_ticket_no": shipment_order_id,
                "request_headers": json.dumps({"Authorization": auth_header}),
                "request_payload": raw_payload,
                "response_payload": json.dumps({"state": ticket.state, "ticket_name": ticket.name}),
            })
            return self._partner_evaluate_case_response(
                False,
                "Update case success: %s" % (ticket.name or shipment_order_id),
                http_status=200,
            )
        except Exception as exc:
            request.env.cr.rollback()
            _logger.exception("Failed evaluating CM ticket from VOMS payload")
            self._create_api_log({
                "direction": "inbound",
                "api_type": "evaluate_case",
                "method": "PATCH",
                "endpoint": endpoint,
                "http_status": 500,
                "success": False,
                "external_ticket_no": shipment_order_id if "shipment_order_id" in locals() else False,
                "request_headers": json.dumps({"Authorization": auth_header}),
                "request_payload": raw_payload,
                "error_message": str(exc),
            })
            return self._partner_evaluate_case_response(True, str(exc), http_status=500)

    @http.route("/idp/cm/v1/evidence/<int:attachment_id>", type="http", auth="public", methods=["GET"], csrf=False)
    def evidence_public_file(self, attachment_id, **kwargs):
        token = (kwargs.get("token") or "").strip()
        if not token or not hmac.compare_digest(token, self._file_token(attachment_id)):
            return request.not_found()
        att = request.env["ir.attachment"].sudo().browse(attachment_id)
        if not att.exists():
            return request.not_found()
        if (att.mimetype or "").startswith("image/"):
            try:
                content = att.raw if hasattr(att, "raw") else att.datas
            except Exception:
                content = att.datas
            if not content:
                return request.not_found()
            if isinstance(content, str):
                import base64
                content = base64.b64decode(content)
            headers = [
                ("Content-Type", att.mimetype or "application/octet-stream"),
                ("Cache-Control", "public, max-age=3600"),
            ]
            return request.make_response(content, headers=headers)
        return request.not_found()
