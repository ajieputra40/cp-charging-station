/** @odoo-module **/

import { registry } from "@web/core/registry";

async function getCurrentPosition() {
    return await new Promise((resolve, reject) => {
        if (!navigator.geolocation) {
            reject(new Error("Geolocation is not supported by this browser."));
            return;
        }
        navigator.geolocation.getCurrentPosition(
            (position) => resolve(position),
            (error) => reject(error),
            {
                enableHighAccuracy: true,
                timeout: 15000,
                maximumAge: 0,
            }
        );
    });
}

registry.category("actions").add("idp_cm_capture_geolocation", async (env, action) => {
    const params = action.params || {};
    const model = params.model;
    const resId = params.res_id;
    const latitudeField = params.latitude_field;
    const longitudeField = params.longitude_field;
    const label = params.label || "location";
    const nextMethod = params.next_method;

    if (!model || !resId || !latitudeField || !longitudeField) {
        env.services.notification.add("Invalid geolocation action parameters.", { type: "danger" });
        return false;
    }

    try {
        const pos = await getCurrentPosition();
        const lat = Number(pos.coords.latitude.toFixed(6));
        const lon = Number(pos.coords.longitude.toFixed(6));

        await env.services.orm.write(model, [resId], {
            [latitudeField]: lat,
            [longitudeField]: lon,
        });

        if (nextMethod) {
            await env.services.orm.call(model, nextMethod, [[resId]], {});
        }

        env.services.notification.add(`Captured ${label}: ${lat}, ${lon}`, { type: "success" });
        await env.services.action.doAction({ type: "ir.actions.client", tag: "reload" });
    } catch (err) {
        let msg = "Failed to capture locationxxx.";
        if (err && typeof err.code !== "undefined") {
            if (err.code === 1) msg = "Location permission denied. Please allow location in browser settings.";
            if (err.code === 2) msg = "Location unavailable. Please enable GPS/location service.";
            if (err.code === 3) msg = "Location request timeout. Please try again.";
        } else if (err && err.data && err.data.message) {
            msg = err.data.message;
        } else if (err && err.message && err.message !== "Odoo Server Error") {
            msg = err.message;
        } else if (err && err.message) {
            msg = "Action failed after location capture. Please check required fields before submitting.";
        }
        env.services.notification.add(err.message, { type: "danger" });
        // env.services.notification.add(msg, { type: "danger" });
    }
    return false;
});
