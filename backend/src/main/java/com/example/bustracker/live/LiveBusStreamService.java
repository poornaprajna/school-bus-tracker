package com.example.bustracker.live;

import com.example.bustracker.dto.LiveDto;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Service;
import org.springframework.web.servlet.mvc.method.annotation.SseEmitter;

import java.io.IOException;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CopyOnWriteArrayList;

@Service
public class LiveBusStreamService {

    private final ConcurrentHashMap<UUID, CopyOnWriteArrayList<SseEmitter>> emitters = new ConcurrentHashMap<>();

    public SseEmitter subscribe(UUID busId) {
        SseEmitter emitter = new SseEmitter(0L); // no timeout
        emitters.computeIfAbsent(busId, k -> new CopyOnWriteArrayList<>()).add(emitter);

        emitter.onCompletion(() -> remove(busId, emitter));
        emitter.onTimeout(() -> remove(busId, emitter));
        emitter.onError((ex) -> remove(busId, emitter));

        try {
            emitter.send(SseEmitter.event().name("open").data("ok").reconnectTime(3000));
        } catch (IOException ignored) {}
        return emitter;
    }

    private void remove(UUID busId, SseEmitter emitter) {
        var list = emitters.get(busId);
        if (list != null) list.remove(emitter);
    }

    public void publish(UUID busId, LiveDto dto) {
        var list = emitters.get(busId);
        if (list == null || list.isEmpty()) return;
        for (SseEmitter emitter : list) {
            try {
                emitter.send(SseEmitter.event()
                        .name("bus")
                        .data(dto, MediaType.APPLICATION_JSON));
            } catch (IOException e) {
                remove(busId, emitter);
            }
        }
    }
}
