from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    idp_cm_inbound_api_key = fields.Char(
        string="Continental Power CP Inbound API Key",
        config_parameter="idp_cm.inbound_api_key",
        help="Bearer API key used by inbound CM API endpoints.",
    )
    idp_cm_voms_base_url = fields.Char(
        string="VOMS Base URL",
        config_parameter="idp_cm.voms_base_url",
    )
    idp_cm_voms_partner_code = fields.Char(
        string="VOMS Partner Code",
        config_parameter="idp_cm.voms_partner_code",
    )
    idp_cm_voms_basic_token = fields.Char(
        string="VOMS Basic Token",
        config_parameter="idp_cm.voms_basic_token",
        help="Basic token value without the 'Basic ' prefix.",
    )
