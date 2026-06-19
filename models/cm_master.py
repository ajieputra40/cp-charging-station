from odoo import api, fields, models


class CmActivityType(models.Model):
    _name = "idp.cm.activity.type"
    _description = "Continental Power CP Activity Type"

    code = fields.Char(required=True)
    name = fields.Char(required=True)
    active = fields.Boolean(default=True)

    _sql_constraints = [
        ("idp_cm_activity_type_code_uniq", "unique(code)", "Activity Type code must be unique."),
    ]


class CmProvince(models.Model):
    _name = "idp.cm.province"
    _description = "Continental Power CP Province"

    name = fields.Char(required=True)
    code = fields.Char(required=True, help="Province short code used in TT number.")
    cluster_id = fields.Many2one("idp.cm.cluster", string="Cluster")
    active = fields.Boolean(default=True)

    _sql_constraints = [
        ("idp_cm_province_code_uniq", "unique(code)", "Province code must be unique."),
    ]

    @api.model
    def init_default_region_data(self):
        cluster_data = [
            {"code": "SMT", "name": "Sumatera"},
            {"code": "JWA", "name": "Jawa"},
            {"code": "KLM", "name": "Kalimantan"},
            {"code": "SLW", "name": "Sulawesi"},
            {"code": "BNU", "name": "Bali Nusra"},
            {"code": "MLP", "name": "Maluku Papua"},
        ]
        province_data = [
            ("ACH", "Aceh", "SMT"),
            ("SUMUT", "Sumatera Utara", "SMT"),
            ("SUMBAR", "Sumatera Barat", "SMT"),
            ("RIAU", "Riau", "SMT"),
            ("JMB", "Jambi", "SMT"),
            ("SUMSEL", "Sumatera Selatan", "SMT"),
            ("BKL", "Bengkulu", "SMT"),
            ("LPG", "Lampung", "SMT"),
            ("BBL", "Kepulauan Bangka Belitung", "SMT"),
            ("KEPRI", "Kepulauan Riau", "SMT"),
            ("BANTEN", "Banten", "JWA"),
            ("DKI", "DKI Jakarta", "JWA"),
            ("JABAR", "Jawa Barat", "JWA"),
            ("JATENG", "Jawa Tengah", "JWA"),
            ("DIY", "DI Yogyakarta", "JWA"),
            ("JATIM", "Jawa Timur", "JWA"),
            ("KALBAR", "Kalimantan Barat", "KLM"),
            ("KALTENG", "Kalimantan Tengah", "KLM"),
            ("KALSEL", "Kalimantan Selatan", "KLM"),
            ("KALTIM", "Kalimantan Timur", "KLM"),
            ("KALUT", "Kalimantan Utara", "KLM"),
            ("SULUT", "Sulawesi Utara", "SLW"),
            ("GOR", "Gorontalo", "SLW"),
            ("SULTENG", "Sulawesi Tengah", "SLW"),
            ("SULBAR", "Sulawesi Barat", "SLW"),
            ("SULSEL", "Sulawesi Selatan", "SLW"),
            ("SULTRA", "Sulawesi Tenggara", "SLW"),
            ("BALI", "Bali", "BNU"),
            ("NTB", "Nusa Tenggara Barat", "BNU"),
            ("NTT", "Nusa Tenggara Timur", "BNU"),
            ("MALUKU", "Maluku", "MLP"),
            ("MALUT", "Maluku Utara", "MLP"),
            ("PBD", "Papua Barat Daya", "MLP"),
            ("PB", "Papua Barat", "MLP"),
            ("PAPUA", "Papua", "MLP"),
            ("PST", "Papua Selatan", "MLP"),
            ("PTG", "Papua Tengah", "MLP"),
            ("PGR", "Papua Pegunungan", "MLP"),
        ]

        Cluster = self.env["idp.cm.cluster"].sudo()
        Province = self.sudo()
        cluster_map = {}
        for values in cluster_data:
            cluster = Cluster.search([("code", "=", values["code"])], limit=1)
            if cluster:
                cluster.write({"name": values["name"], "active": True})
            else:
                cluster = Cluster.create({"code": values["code"], "name": values["name"], "active": True})
            cluster_map[values["code"]] = cluster

        for code, name, cluster_code in province_data:
            province = Province.search([("code", "=", code)], limit=1)
            vals = {"name": name, "cluster_id": cluster_map[cluster_code].id, "active": True}
            if province:
                province.write(vals)
            else:
                Province.create({"code": code, **vals})


class CmErrorCategory(models.Model):
    _name = "idp.cm.error.category"
    _description = "Continental Power CP Error Category"

    code = fields.Char(required=True)
    name = fields.Char(string="Label", required=True)
    active = fields.Boolean(default=True)

    _sql_constraints = [
        ("idp_cm_error_category_code_uniq", "unique(code)", "Error category code must be unique."),
    ]

    def name_get(self):
        return [(rec.id, f"{rec.code} - {rec.name}") for rec in self]


class CmErrorDetail(models.Model):
    _name = "idp.cm.error.detail"
    _description = "Continental Power CP Error Detail"

    code = fields.Char(required=True)
    name = fields.Char(string="Label", required=True)
    active = fields.Boolean(default=True)

    _sql_constraints = [
        ("idp_cm_error_detail_code_uniq", "unique(code)", "Error detail code must be unique."),
    ]

    def name_get(self):
        return [(rec.id, f"{rec.code} - {rec.name}") for rec in self]


class CmHandlingAction(models.Model):
    _name = "idp.cm.handling.action"
    _description = "Continental Power CP Handling Action"

    code = fields.Char(required=True)
    name = fields.Char(string="Label", required=True)
    active = fields.Boolean(default=True)

    _sql_constraints = [
        ("idp_cm_handling_action_code_uniq", "unique(code)", "Handling action code must be unique."),
    ]

    def name_get(self):
        return [(rec.id, f"{rec.code} - {rec.name}") for rec in self]


class CmCluster(models.Model):
    _name = "idp.cm.cluster"
    _description = "Continental Power CP Cluster"

    name = fields.Char(required=True)
    code = fields.Char(required=True, help="Cluster short code used in TT number.")
    province_ids = fields.One2many("idp.cm.province", "cluster_id", string="Provinces")
    manager_user_id = fields.Many2one("res.users", string="Cluster Manager")
    member_user_ids = fields.Many2many("res.users", string="Cluster Members")
    active = fields.Boolean(default=True)


class CmStation(models.Model):
    _name = "idp.cm.station"
    _description = "Continental Power CP Charging Station"

    name = fields.Char()
    station_partner_id = fields.Char(required=True, index=True)
    latitude = fields.Float(string="Lat", digits=(16, 6))
    longitude = fields.Float(string="Long", digits=(16, 6))
    staff_in_charge_id = fields.Many2one("hr.employee", string="Staff in Charge")
    province_master_id = fields.Many2one("idp.cm.province", string="Province")
    province_id = fields.Char(help="External province id from source system.")
    district_id = fields.Char()
    ward_id = fields.Char()
    address = fields.Char()
    phone_number = fields.Char()
    cluster_id = fields.Many2one("idp.cm.cluster")
    active = fields.Boolean(default=True)

    @api.onchange("province_master_id")
    def _onchange_province_master_id(self):
        for rec in self:
            rec.cluster_id = rec.province_master_id.cluster_id

    _sql_constraints = [
        ("station_partner_id_uniq", "unique(station_partner_id)", "Station Partner ID must be unique."),
    ]
