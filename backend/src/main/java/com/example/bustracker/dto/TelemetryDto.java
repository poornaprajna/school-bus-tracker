package com.example.bustracker.dto;

public class TelemetryDto {
    private String busId;
    private double lat;
    private double lon;
    private Double speedKmh;
    private Long ts;

    public String getBusId() { return busId; }
    public void setBusId(String busId) { this.busId = busId; }

    public double getLat() { return lat; }
    public void setLat(double lat) { this.lat = lat; }

    public double getLon() { return lon; }
    public void setLon(double lon) { this.lon = lon; }

    public Double getSpeedKmh() { return speedKmh; }
    public void setSpeedKmh(Double speedKmh) { this.speedKmh = speedKmh; }

    public Long getTs() { return ts; }
    public void setTs(Long ts) { this.ts = ts; }
}
