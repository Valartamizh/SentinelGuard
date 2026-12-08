package com.sentinelguard.service;

import com.sentinelguard.entity.EventCategory;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

/** Applies the same metadata boundary to new submissions and pre-migration rows. */
final class TelemetryMetadata {
    private TelemetryMetadata() {}

    static Map<String,Object> project(EventCategory category, Map<String,Object> supplied) {
        Map<String, Object> result = new HashMap<>();
        if (supplied == null) return result;
        if (category == EventCategory.CLIPBOARD) {
            Object format = supplied.get("formatCategory");
            if (format instanceof String && Set.of("TEXT", "FILES", "IMAGE", "GENERIC", "UNKNOWN", "OTHER_DATA").contains(format))
                result.put("formatCategory", format);
            Object seq = supplied.get("sequenceNumber");
            if (seq instanceof Integer || seq instanceof Long) result.put("sequenceNumber", seq);
            return result;
        }
        var fields = switch (category) {
            case PROCESS -> List.of("processName", "pid", "ppid", "createTime");
            case USB -> List.of("driveLetter", "mountPoint", "filesystem", "deviceCategory", "deviceDisplayName");
            default -> List.of("processName", "applicationName", "pid");
        };
        for (String field : fields) {
            Object value = supplied.get(field);
            if (value instanceof Number || value instanceof String s && s.length() <= 128)
                result.put(field, value);
        }
        if (category == EventCategory.SCREEN_RECORDING || category == EventCategory.SCREEN_SHARING)
            result.put("activeCaptureConfirmed", false);
        return result;
    }
}
