from odoo import fields, models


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
    active = fields.Boolean(default=True)

    _sql_constraints = [
        ("idp_cm_province_code_uniq", "unique(code)", "Province code must be unique."),
    ]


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

    _sql_constraints = [
        ("station_partner_id_uniq", "unique(station_partner_id)", "Station Partner ID must be unique."),
    ]
