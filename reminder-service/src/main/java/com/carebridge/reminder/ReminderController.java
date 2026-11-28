package com.carebridge.reminder;

import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.util.List;
import java.util.Locale;
import java.util.Map;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

/**
 * Generates follow-up reminder messages (SMS / WhatsApp previews) in English, Hindi, Telugu and Tamil.
 * Nothing is actually sent: the backend logs the preview to its document store and offers a simulated-send button.
 * Only a patient reference and first name are received (no clinical data).
 */
@RestController
public class ReminderController {

    public record ReminderRequest(String patientRef, String firstName, String language, String kind, String dueDate) {}

    public record Message(String sendAt, String channel, String text) {}

    public record ReminderResponse(String patientRef, List<Message> messages) {}

    private static final Map<String, String> TEMPLATES = Map.of(
        "en", "Hi %s, this is CareBridge. Reminder: %s on %s. Reply 1 to confirm, 2 to reschedule.",
        "hi", "नमस्ते %s, यह केयरब्रिज है। याद दिलाना: %3$s को %2$s। पुष्टि के लिए 1, समय बदलने के लिए 2 भेजें।",
        "te", "నమస్కారం %s, ఇది కేర్‌బ్రిడ్జ్. గుర్తు: %3$s న %2$s. నిర్ధారించడానికి 1, మార్చడానికి 2 పంపండి.",
        "ta", "வணக்கம் %s, இது கேர்பிரிட்ஜ். நினைவூட்டல்: %3$s அன்று %2$s. உறுதிப்படுத்த 1, மாற்ற 2 அனுப்பவும்."
    );

    @PostMapping("/reminders/schedule")
    public ReminderResponse schedule(@RequestBody ReminderRequest req) {
        String lang = TEMPLATES.containsKey(req.language()) ? req.language() : "en";
        LocalDateTime due = LocalDateTime.parse(req.dueDate().length() > 19 ? req.dueDate().substring(0, 19) : req.dueDate());
        String date = due.format(DateTimeFormatter.ofPattern("dd MMM", Locale.ENGLISH));
        String first = req.firstName() == null ? "there" : req.firstName();
        String text = String.format(TEMPLATES.get(lang), first, req.kind(), date);
        return new ReminderResponse(req.patientRef(), List.of(
            new Message(due.minusDays(2).toString(), "SMS", text),
            new Message(due.minusHours(3).toString(), "WhatsApp", text)));
    }

    @GetMapping("/health")
    public Map<String, String> health() {
        return Map.of("status", "ok");
    }
}
