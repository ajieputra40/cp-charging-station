import base64

from odoo import _, api, fields, models
from odoo.exceptions import UserError


ATP_CHECKLISTS = [
    ("Periksa pondasi dasar", "Dasar dan tiang penopang dibangun dengan kokoh, memastikan ketinggian operasional sesuai desain dan keseimbangan terjaga."),
    ("Pemeriksaan Instalasi", "Lubang masuk kabel tertutup rapat dengan pipa pelindung (conduit). Tidak berlaku untuk charger AC."),
    ("Pengujian kelistrikan", "Tegangan IN/OUT/ Insulation / VGN Charger diperiksa dan diuji secara menyeluruh sebelum dioperasikan."),
    ("Identifikasi", "Charger dirancang dengan identifikasi yang telah disetujui."),
    ("Inspeksi bagian dalam dan luar perangkat", "Bagian luar dan dalam perangkat bebas dari penyok, goresan, korosi, retak, masuknya air, atau kerusakan lain."),
    ("Pemeriksaan Kunci dan Pintu Charger", "Kunci dan pintu depan/belakang dapat dibuka, ditutup, dan terkunci dengan baik."),
    ("Dudukan Charging Gun", "Charging gun dapat dimasukkan ke dudukannya dengan normal."),
    ("Label", "Label dan parameter terpasang lengkap sesuai persyaratan."),
    ("Fungsi Tombol Darurat (Emergency Button)", "Saat tombol emergency ditekan, charger menghentikan proses pengisian dan suplai daya."),
    ("Layar Tampilan (Display Monitor)", "Layar berfungsi dengan baik dan respons sentuhan sensitif terhadap pengoperasian."),
    ("LED Indikator Status", "Status LED sesuai: Hijau Available, Biru In Use, Merah Fault."),
    ("Charging Test", "Pengisian dapat dimulai dan dihentikan melalui transaksi APP maupun Autocharge / QR Code."),
    ("Hasil", "OK/Lolos atau NOK/Tidak Lolos."),
]

PM_CHECKLISTS = [
    ("Verifikasi Jumlah Aset", "Jumlah aset dan status operasional diverifikasi sesuai dengan Catatan Inventaris Aset."),
    ("Pembersihan Bagian Luar Peralatan dan Area Stasiun Pengisian / Kabinet Penukaran Baterai", "Area stasiun serta seluruh peralatan dibersihkan, sampah dan lumpur dibuang ke lokasi yang ditentukan."),
    ("Rambu / Signage", "Papan tanda dalam kondisi baik, tidak rusak atau miring, dan lampu penerangan berfungsi normal."),
    ("Sistem Penerangan", "Lampu beroperasi normal; pengaturan timer sudah benar dan disesuaikan."),
    ("Wheel Stopper & Marka Parkir", "Wheel stopper terpasang dengan kuat; marka tidak memudar lebih dari 10%; pondasi beton dalam kondisi baik."),
    ("Sistem Proteksi Kebakaran", "Kabinet APAR, indikator, label, checklist, dan aksesori dalam kondisi baik."),
    ("Label & Stiker", "Label aset, peraturan, papan informasi, dan kode QR lengkap serta terbaca jelas."),
    ("Kabinet Jaringan (Rack)", "Kabinet aman, tidak korosi, perangkat tidak rusak atau panas berlebih."),
    ("Sistem CCTV", "Kamera berfungsi normal, cakupan area sesuai, waktu sinkron dengan waktu setempat."),
    ("Kabinet Listrik (ACPDB)", "Kabinet baik, label dan diagram tersedia, kabel aman, penutup fasa terpasang."),
    ("Charger AC", "Charger, display, konektor, pendingin, firmware, dan charging test minimum 15 menit berjalan normal."),
    ("Charger DC / Ultra-Fast Charger", "Charger, display, konektor, pendingin, firmware, dan charging test minimum 15 menit berjalan normal."),
    ("Kabinet Penukaran Baterai", "Kabinet normal, display baik, dan jumlah baterai di seluruh slot mencukupi."),
]

PM_PHOTOS = [
    ("parking_lot", "Foto Parking Lot", True),
    ("name_plate", "Name Plate Charger", True),
    ("ocpp_signal", "Foto Layar OCPP Hijau dan Signal Simcard", True),
    ("front_side", "Front Side Charger", True),
    ("back_side", "Back Side Charger", True),
    ("right_side", "Right Side Charger", True),
    ("left_side", "Left Side Charger", True),
    ("civil_foundation", "Civil Foundation", True),
    ("url_charge_id_authkey", "URL, Charge ID, Authkey", True),
    ("kwh_meter", "FOTO KWH METER", True),
    ("pln_id", "PLN ID PELANGGAN", False),
    ("pdb_panel_open", "PDB PANEL (OPEN)", True),
    ("gun_cable", "GUN CABLE", True),
    ("rs_voltage", "R-S Voltage (3 Phase)", True),
    ("rt_voltage", "R-T Voltage (3 Phase)", True),
    ("st_voltage", "S-T Voltage (3 Phase)", True),
    ("rn_voltage", "R-N Voltage (1 Phase)", True),
    ("sn_voltage", "S-N Voltage (1 Phase)", True),
    ("tn_voltage", "T-N Voltage (1 Phase)", True),
    ("gn_voltage", "G-N Voltage (GROUNDING)", True),
    ("charging_test", "CHARGING TEST", True),
    ("charging_history", "CHARGING History", True),
    ("before_photo", "BEFORE", True),
    ("after_photo", "AFTER", True),
    ("action_photo", "ACTION", True),
]


class IdpPmAtpTicket(models.Model):
    _name = "idp.pm.atp.ticket"
    _description = "Continental Power PM ATP Ticket"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "id desc"

    name = fields.Char(default="New", readonly=True, copy=False, tracking=True)
    ticket_type = fields.Selection([("pm", "PM"), ("atp", "ATP")], required=True, tracking=True)
    state = fields.Selection([
        ("draft", "Draft"),
        ("waiting_manager", "Waiting Region Manager"),
        ("assigned", "Assigned"),
        ("submitted", "Submitted"),
        ("approved", "Approved"),
        ("cancelled", "Cancelled"),
    ], default="draft", tracking=True)

    station_id = fields.Many2one("idp.cm.station", string="Station", tracking=True)
    station_code = fields.Char(required=True, tracking=True)
    site_name = fields.Char(required=True, tracking=True)
    charger_serial_no = fields.Char(string="SN Charger", tracking=True)
    site_reference = fields.Char(string="ATP Reference", tracking=True)
    province_master_id = fields.Many2one("idp.cm.province", string="Province", required=True, tracking=True)
    cluster_id = fields.Many2one("idp.cm.cluster", string="Cluster", required=True, tracking=True)
    manager_id = fields.Many2one("res.users", string="Region Manager", tracking=True)
    engineer_id = fields.Many2one("res.users", string="Technician", tracking=True)
    engineer_employee_id = fields.Many2one("hr.employee", compute="_compute_engineer_employee", store=False)
    technician_phone = fields.Char(compute="_compute_engineer_employee", store=False)

    pm_date = fields.Date(string="Maintenance Date")
    atp_date = fields.Date(string="Date")
    charger_serial_short = fields.Char(string="Nomor Serial Charger")
    vgreen_setup_pic_id = fields.Many2one("hr.employee", string="VGREEN SETUP PIC")
    vgreen_operation_pic_id = fields.Many2one("hr.employee", string="VGREEN OPERATION PIC")
    cp_pic = fields.Char(string="CP PIC")
    atp_issue = fields.Text(string="Issue")
    handover_month = fields.Integer(string="Waktu Serah Terima (bulan)")
    atp_start_time = fields.Float(string="Jam Mulai ATP")
    atp_end_time = fields.Float(string="Jam Selesai ATP")

    pm_overall_status = fields.Selection([
        ("ok", "OK"),
        ("ok_with_note", "OK with note"),
        ("nok", "NOK"),
    ], string="Overall Status")
    pm_conclusion = fields.Text(string="Kesimpulan")
    pm_issue = fields.Text(string="Issue")
    pm_root_cause = fields.Text(string="Root Cause")
    pm_corrective_action = fields.Text(string="Corrective Action")
    pm_responsible = fields.Selection([
        ("chargecore", "CHARGECORE"),
        ("starcharge", "STARCHARGE"),
        ("vgreen", "VGREEN"),
        ("cp", "CP"),
    ], string="Responsible")
    pm_target_finish_date = fields.Date(string="Target Selesai")

    submitted_date = fields.Datetime(readonly=True)
    approved_date = fields.Datetime(readonly=True)
    pdf_attachment_id = fields.Many2one("ir.attachment", string="Generated PDF", readonly=True)

    checklist_line_ids = fields.One2many("idp.pm.atp.ticket.checklist", "ticket_id", string="Checklist")
    photo_line_ids = fields.One2many("idp.pm.atp.ticket.photo", "ticket_id", string="PM Photos")

    _sql_constraints = [
        ("idp_pm_atp_ticket_name_uniq", "unique(name)", "PM/ATP ticket number must be unique."),
    ]

    @api.depends("engineer_id")
    def _compute_engineer_employee(self):
        Employee = self.env["hr.employee"].sudo()
        for rec in self:
            employee = Employee.search([("user_id", "=", rec.engineer_id.id)], limit=1) if rec.engineer_id else False
            rec.engineer_employee_id = employee
            rec.technician_phone = (employee.mobile_phone or employee.work_phone or "") if employee else ""

    @api.onchange("province_master_id")
    def _onchange_province_master_id(self):
        for rec in self:
            rec.cluster_id = rec.province_master_id.cluster_id
            rec.manager_id = rec.cluster_id.manager_user_id

    def _ensure_region_fields(self):
        for rec in self:
            if rec.province_master_id and not rec.cluster_id:
                rec.cluster_id = rec.province_master_id.cluster_id
            if rec.cluster_id and not rec.manager_id:
                rec.manager_id = rec.cluster_id.manager_user_id

    @api.onchange("station_id")
    def _onchange_station_id(self):
        for rec in self:
            if not rec.station_id:
                continue
            rec.province_master_id = rec.station_id.province_master_id
            rec.cluster_id = rec.station_id.cluster_id
            rec.manager_id = rec.station_id.cluster_id.manager_user_id
            if not rec.site_reference:
                rec.site_reference = rec.station_id.station_partner_id
            if not rec.station_code:
                rec.station_code = rec.station_id.station_partner_id
            if not rec.site_name:
                rec.site_name = rec.station_id.name

    @api.onchange("ticket_type")
    def _onchange_ticket_type(self):
        for rec in self:
            if not rec.ticket_type or rec.state != "draft":
                continue
            rec._rebuild_template_lines()

    @api.model_create_multi
    def create(self, vals_list):
        Province = self.env["idp.cm.province"]
        records = super().create(vals_list)
        for vals, rec in zip(vals_list, records):
            if vals.get("province_master_id") and not rec.cluster_id:
                province = Province.browse(vals["province_master_id"])
                rec.cluster_id = province.cluster_id
                rec.manager_id = province.cluster_id.manager_user_id
        for rec in records.filtered("ticket_type"):
            rec._rebuild_template_lines()
        return records

    def write(self, vals):
        res = super().write(vals)
        if vals.get("province_master_id") and not vals.get("cluster_id"):
            for rec in self:
                rec.cluster_id = rec.province_master_id.cluster_id
                rec.manager_id = rec.cluster_id.manager_user_id
        if "ticket_type" in vals:
            for rec in self.filtered(lambda r: r.state == "draft" and r.ticket_type):
                rec._rebuild_template_lines()
        return res

    def _rebuild_template_lines(self):
        for rec in self:
            checklist_commands = [(5, 0, 0)]
            photo_commands = [(5, 0, 0)]
            if rec.ticket_type == "atp":
                for idx, (name, description) in enumerate(ATP_CHECKLISTS, start=1):
                    checklist_commands.append((0, 0, {
                        "sequence": idx,
                        "name": name,
                        "description": description,
                        "allowed_answer_type": "atp",
                    }))
            elif rec.ticket_type == "pm":
                for idx, (name, description) in enumerate(PM_CHECKLISTS, start=1):
                    checklist_commands.append((0, 0, {
                        "sequence": idx,
                        "name": name,
                        "description": description,
                        "allowed_answer_type": "pm",
                    }))
                for idx, (code, name, required) in enumerate(PM_PHOTOS, start=1):
                    photo_commands.append((0, 0, {
                        "sequence": idx,
                        "code": code,
                        "name": name,
                        "required": required,
                    }))
            rec.checklist_line_ids = checklist_commands
            rec.photo_line_ids = photo_commands

    def action_send_to_manager(self):
        for rec in self:
            rec._ensure_region_fields()
            if not rec.province_master_id:
                raise UserError(_("Province is required."))
            if not rec.cluster_id:
                raise UserError(_("Cluster is still empty. Please check the selected province master data has a cluster assigned."))
            rec.write({"state": "waiting_manager"})

    def action_assign_engineer(self):
        for rec in self:
            if not rec.engineer_id:
                raise UserError(_("Please select technician first."))
            rec.write({"state": "assigned"})

    def action_submit_ticket(self):
        for rec in self:
            rec._validate_submission()
            if rec.name == "New":
                rec.name = rec._generate_ticket_name()
            rec.write({
                "state": "submitted",
                "submitted_date": fields.Datetime.now(),
            })
            rec._generate_pdf_attachment()

    def action_approve_ticket(self):
        self.write({
            "state": "approved",
            "approved_date": fields.Datetime.now(),
        })

    def action_cancel_ticket(self):
        self.write({"state": "cancelled"})

    def action_download_pdf(self):
        self.ensure_one()
        if not self.pdf_attachment_id:
            self._generate_pdf_attachment()
        return {
            "type": "ir.actions.act_url",
            "url": f"/web/content/{self.pdf_attachment_id.id}?download=true",
            "target": "self",
        }

    def _validate_submission(self):
        for rec in self:
            missing = []
            if rec.ticket_type == "pm":
                if not rec.pm_date:
                    missing.append(_("Maintenance Date"))
                if not rec.pm_overall_status:
                    missing.append(_("Overall Status"))
                for line in rec.checklist_line_ids:
                    if not line.answer:
                        missing.append(_("Checklist: %s") % line.name)
                for photo in rec.photo_line_ids.filtered("required"):
                    if not photo.image:
                        missing.append(_("Photo: %s") % photo.name)
            elif rec.ticket_type == "atp":
                required_fields = [
                    ("atp_date", _("Date")),
                    ("charger_serial_short", _("Nomor Serial Charger")),
                    ("vgreen_setup_pic_id", _("VGREEN SETUP PIC")),
                    ("vgreen_operation_pic_id", _("VGREEN OPERATION PIC")),
                    ("cp_pic", _("CP PIC")),
                    ("handover_month", _("Waktu Serah Terima")),
                    ("atp_start_time", _("Jam Mulai ATP")),
                    ("atp_end_time", _("Jam Selesai ATP")),
                    ("atp_issue", _("Issue")),
                ]
                for field_name, label in required_fields:
                    if not rec[field_name]:
                        missing.append(label)
                for line in rec.checklist_line_ids:
                    if line.answer not in ("ok", "nok"):
                        missing.append(_("Checklist: %s") % line.name)
            if missing:
                raise UserError(_("Please complete the following fields before submit:\n- %s") % "\n- ".join(missing))

    def _generate_ticket_name(self):
        self.ensure_one()
        if self.ticket_type == "pm":
            work_date = self.pm_date or fields.Date.context_today(self)
            date_part = f"{work_date.day}/{work_date.month}/{work_date.year}"
            return f"PM-{date_part}_{self.station_code}_{self.site_name}"
        province_name = self.province_master_id.name or ""
        site_reference = self.site_reference or (self.station_id.station_partner_id if self.station_id else "")
        return f"ATP {site_reference}_{self.station_code} {province_name}".strip()

    def _generate_pdf_attachment(self):
        for rec in self:
            report_xmlid = "idp_charging_station.report_idp_atp_ticket" if rec.ticket_type == "atp" else "idp_charging_station.report_idp_pm_ticket"
            pdf_content, _ = self.env["ir.actions.report"]._render_qweb_pdf(
                report_xmlid,
                res_ids=[rec.id],
            )
            attachment = self.env["ir.attachment"].sudo().create({
                "name": f"{rec.name}.pdf",
                "type": "binary",
                "datas": base64.b64encode(pdf_content),
                "mimetype": "application/pdf",
                "res_model": rec._name,
                "res_id": rec.id,
            })
            rec.pdf_attachment_id = attachment.id


class IdpPmAtpTicketChecklist(models.Model):
    _name = "idp.pm.atp.ticket.checklist"
    _description = "PM ATP Ticket Checklist"
    _order = "sequence, id"

    ticket_id = fields.Many2one("idp.pm.atp.ticket", required=True, ondelete="cascade")
    sequence = fields.Integer(default=10)
    name = fields.Char(required=True)
    description = fields.Text()
    allowed_answer_type = fields.Selection([("pm", "PM"), ("atp", "ATP")], required=True)
    answer = fields.Selection([
        ("na", "N/A"),
        ("ok", "OK"),
        ("nok", "NOK"),
    ], string="Answer")
    remarks = fields.Text()


class IdpPmAtpTicketPhoto(models.Model):
    _name = "idp.pm.atp.ticket.photo"
    _description = "PM Ticket Photo"
    _order = "sequence, id"

    ticket_id = fields.Many2one("idp.pm.atp.ticket", required=True, ondelete="cascade")
    sequence = fields.Integer(default=10)
    code = fields.Char(required=True)
    name = fields.Char(required=True)
    required = fields.Boolean(default=True)
    image = fields.Binary(attachment=True)
    image_filename = fields.Char()
    note = fields.Char()
