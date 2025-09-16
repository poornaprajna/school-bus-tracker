package com.example.bustracker.controller;

import com.example.bustracker.entity.Bus;
import com.example.bustracker.repo.BusRepository;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.net.URI;
import java.util.List;
import java.util.UUID;

@RestController
@RequestMapping("/api/buses")
public class BusController {
    private final BusRepository busRepository;

    public BusController(BusRepository busRepository) {
        this.busRepository = busRepository;
    }

    @GetMapping
    public List<Bus> list() {
        return busRepository.findAll();
    }

    @PostMapping
    public ResponseEntity<Bus> create(@RequestBody Bus b) {
        b.setId(null);
        Bus saved = busRepository.save(b);
        return ResponseEntity.created(URI.create("/api/buses/" + saved.getId())).body(saved);
    }

    @GetMapping("{id}")
    public ResponseEntity<Bus> get(@PathVariable UUID id) {
        return busRepository.findById(id).map(ResponseEntity::ok).orElse(ResponseEntity.notFound().build());
    }
}
