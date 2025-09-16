package com.example.bustracker.controller;

import com.example.bustracker.live.LiveBusStreamService;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.servlet.mvc.method.annotation.SseEmitter;

import java.util.UUID;

@RestController
@RequestMapping("/api/live")
public class LiveController {

    private final LiveBusStreamService liveService;

    public LiveController(LiveBusStreamService liveService) {
        this.liveService = liveService;
    }

    @GetMapping(value = "/bus/{busId}", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public SseEmitter streamBus(@PathVariable UUID busId) {
        return liveService.subscribe(busId);
    }
}
