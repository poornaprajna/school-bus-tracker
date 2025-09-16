package com.example.bustracker.controller;

import com.example.bustracker.dto.TelemetryDto;
import com.example.bustracker.dto.LiveDto;
import com.example.bustracker.entity.Bus;
import com.example.bustracker.entity.BusLocation;
import com.example.bustracker.live.LiveBusStreamService;
import com.example.bustracker.repo.BusLocationRepository;
import com.example.bustracker.repo.BusRepository;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.time.Instant;
import java.util.Optional;
import java.util.UUID;

@RestController
@RequestMapping("/api/telemetry")
public class TelemetryController {

    private final BusRepository busRepository;
    private final BusLocationRepository busLocationRepository;
    private final LiveBusStreamService liveService;

    public TelemetryController(BusRepository busRepository, BusLocationRepository busLocationRepository,
                               LiveBusStreamService liveService) {
        this.busRepository = busRepository;
        this.busLocationRepository = busLocationRepository;
        this.liveService = liveService;
    }

    @PostMapping
    public ResponseEntity<Void> ingest(@RequestBody TelemetryDto dto) {
        UUID busId;
        try {
            busId = UUID.fromString(dto.getBusId());
        } catch (Exception e) {
            return ResponseEntity.badRequest().build();
        }

        Optional<Bus> busOpt = busRepository.findById(busId);
        if (busOpt.isEmpty()) {
            return ResponseEntity.notFound().build();
        }

        Bus bus = busOpt.get();

        BusLocation loc = new BusLocation();
        loc.setBus(bus);
        loc.setLat(dto.getLat());
        loc.setLon(dto.getLon());
        loc.setSpeedKmh(dto.getSpeedKmh());
        if (dto.getTs() != null) {
            loc.setTs(Instant.ofEpochMilli(dto.getTs()));
        } else {
            loc.setTs(Instant.now());
        }
        busLocationRepository.save(loc);

        // publish SSE event
        LiveDto live = new LiveDto(bus.getId().toString(), loc.getLat(), loc.getLon(),
                loc.getSpeedKmh(), loc.getTs().toEpochMilli());
        liveService.publish(bus.getId(), live);

        return ResponseEntity.accepted().build();
    }
}
