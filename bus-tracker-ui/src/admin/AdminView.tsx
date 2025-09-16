import React, { useEffect, useState } from 'react'
type Bus = { id?:string; name:string; plate?:string; capacity?:number }

export default function AdminView(){
  const [name, setName] = useState('Route 1')
  const [plate, setPlate] = useState('ABC-123')
  const [capacity, setCapacity] = useState(40)
  const [buses, setBuses] = useState<Bus[]>([])
  const [loading, setLoading] = useState(false)

  async function createBus(){
    setLoading(true)
    try {
      const res = await fetch('/api/buses', {
        method:'POST',
        headers:{'Content-Type':'application/json'},
        body: JSON.stringify({ name, plate, capacity })
      })
      if(!res.ok) throw new Error('Failed to create bus')
      await listBuses()
    } finally { setLoading(false) }
  }

  async function listBuses(){
    const res = await fetch('/api/buses')
    setBuses(await res.json())
  }

  useEffect(()=>{ listBuses() }, [])

  return (
    <div>
      <h2>Admin</h2>
      <div className="row">
        <div style={{flex:'1 1 220px'}}><label>Name</label><input value={name} onChange={e=>setName(e.target.value)} /></div>
        <div style={{flex:'1 1 220px'}}><label>Plate</label><input value={plate} onChange={e=>setPlate(e.target.value)} /></div>
        <div style={{flex:'1 1 160px'}}><label>Capacity</label><input type="number" value={capacity} onChange={e=>setCapacity(parseInt(e.target.value || '0'))} /></div>
        <div style={{alignSelf:'end'}}><button className="btn" onClick={createBus} disabled={loading}>{loading?'Saving…':'Create Bus'}</button></div>
      </div>
      <h3 style={{marginTop:16}}>Buses</h3>
      <div style={{overflowX:'auto'}}>
        <table style={{width:'100%', borderCollapse:'collapse'}}>
          <thead>
            <tr>
              <th style={{textAlign:'left', padding:8, borderBottom:'1px solid #eee'}}>ID</th>
              <th style={{textAlign:'left', padding:8, borderBottom:'1px solid #eee'}}>Name</th>
              <th style={{textAlign:'left', padding:8, borderBottom:'1px solid #eee'}}>Plate</th>
              <th style={{textAlign:'left', padding:8, borderBottom:'1px solid #eee'}}>Capacity</th>
            </tr>
          </thead>
          <tbody>
            {buses.map(b => (
              <tr key={b.id}>
                <td style={{padding:8, borderBottom:'1px solid #f3f4f6'}}>{b.id}</td>
                <td style={{padding:8, borderBottom:'1px solid #f3f4f6'}}>{b.name}</td>
                <td style={{padding:8, borderBottom:'1px solid #f3f4f6'}}>{b.plate}</td>
                <td style={{padding:8, borderBottom:'1px solid #f3f4f6'}}>{b.capacity}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
