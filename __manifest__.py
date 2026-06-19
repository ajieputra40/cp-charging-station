{
    "name": "Continental Power CP Charging Station",
    "summary": "Trouble Ticket for VOMS Continental Power CP charging station operations",
    "version": "18.0.1.0.0",
    "license": "LGPL-3",
    "category": "Services/Helpdesk",
    "depends": ["base", "mail", "hr", "web", "ica_web_responsive"],
    "data": [
        "security/groups.xml",
        "security/ir.model.access.csv",
        "security/rules.xml",
        "data/ir_sequence.xml",
        "data/ir_sequence_api_log.xml",
        "data/cm_activity_type_data.xml",
        "data/cm_region_data.xml",
        "views/cm_master_views.xml",
        "views/cm_ticket_views.xml",
        "views/cm_part_views.xml",
        "views/pm_atp_ticket_views.xml",
        "views/cm_api_log_views.xml",
        "report/pm_atp_ticket_report.xml",
        "views/cm_menu.xml",
        "views/res_config_settings_views.xml"
    ],
    "assets": {
        "web.assets_backend": [
            "idp_charging_station/static/src/webclient/menu_badge.js",
            "idp_charging_station/static/src/webclient/menu_badge.xml",
            "idp_charging_station/static/src/webclient/geolocation_capture_action.js",
        ],
    },
    "installable": True,
}
