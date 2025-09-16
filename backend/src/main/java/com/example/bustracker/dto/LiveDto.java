package com.example.bustracker.dto;

public class LiveDto {
    private String busId;
    private double lat;
    private double lon;
    private Double speedKmh;
    private long ts;

    public LiveDto() {}

    public LiveDto(String busId, double lat, double lon, Double speedKmh, long ts) {
        this.busId = busId; this.lat = lat; this.lon = lon; this.speedKmh = speedKmh; this.ts = ts;
    }

    public String getBusId() { return busId; }
    public void setBusId(String busId) { this.busId = busId; }
    public double getLat() { return lat; }
    public void setLat(double lat) { this.lat = lat; }
    public double getLon() { return lon; }
    public void setLon(double lon) { this.lon = lon; }
    public Double getSpeedKmh() { return speedKmh; }
    public void setSpeedKmh(Double speedKmh) { this.speedKmh = speedKmh; }
    public long getTs() { return ts; }
    public void setTs(long ts) { this.ts = ts; }
}
