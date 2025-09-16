import React, { useEffect, useRef, useState } from 'react'
import { MapContainer, TileLayer, Marker, Popup } from 'react-leaflet'
type Live = { busId:string; lat:number; lon:number; speedKmh?:number; ts:number }

export default function ParentView(){
  const [busId, setBusId] = useState('')
  const [live, setLive] = useState<Live | null>(null)
  const esRef = useRef<EventSource|null>(null)

  function connect(){
    if(!busId) return
    if(esRef.current) esRef.current.close()
    const es = new EventSource(`/api/live/bus/${busId}`)
    es.addEventListener('open', ()=> console.log('SSE open'))
    es.addEventListener('bus', (e:any)=> setLive(JSON.parse(e.data)))
    es.onerror = ()=>{ console.warn('SSE error, closing'); es.close() }
    esRef.current = es
  }
  useEffect(()=>()=>{ esRef.current?.close() },[])

  return (
    <div>
      <div className="row">
        <div style={{flex:'1 1 300px'}}>
          <label>Bus ID</label>
          <input value={busId} onChange={e=>setBusId(e.target.value)} placeholder="Paste a bus UUID"/>
        </div>
        <div style={{alignSelf:'end'}}>
          <button className="btn" onClick={connect} disabled={!busId}>Connect</button>
        </div>
      </div>

      {!live ? <p style={{marginTop:12}}>Enter a Bus ID and click Connect to start streaming live location.</p> : (
        <div style={{marginTop:16}}>
          <div className="badge">Live • {new Date(live.ts).toLocaleTimeString()}</div>
          <div style={{height:'60vh', marginTop:12}}>
            <MapContainer center={[live.lat, live.lon]} zoom={14} style={{height:'100%', width:'100%'}}>
              <TileLayer url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
              <Marker position={[live.lat, live.lon]}>
                <Popup>Bus {live.busId.slice(0,8)}<br/>Speed: {Math.round(live.speedKmh || 0)} km/h</Popup>
              </Marker>
            </MapContainer>
          </div>
        </div>
      )}
    </div>
  )
}
