import React, { useState } from 'react'
import ParentView from './parent/ParentView'
import AdminView from './admin/AdminView'

export default function App(){
  const [tab, setTab] = useState<'parent'|'admin'>('parent')
  return (
    <div className="container">
      <h1 style={{margin:'16px 0'}}>School Bus Tracker</h1>
      <nav>
        <button className={tab==='parent'?'active':''} onClick={()=>setTab('parent')}>Parent</button>
        <button className={tab==='admin'?'active':''} onClick={()=>setTab('admin')}>Admin</button>
      </nav>
      <div className="card">
        {tab==='parent' ? <ParentView/> : <AdminView/>}
      </div>
    </div>
  )
}
