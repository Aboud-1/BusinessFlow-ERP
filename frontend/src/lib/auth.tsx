import React,{createContext,useContext,useEffect,useState} from 'react'
import {api,setToken,setBaseCurrency} from './api'
const Ctx=createContext<any>(null)
export function AuthProvider({children}:{children:React.ReactNode}){
 const [user,setUser]=useState<any>(null); const [loading,setLoading]=useState(true); const [company,setCompany]=useState<any>(null)
 const refreshCompany=async()=>{ try{ const c=await api('/company/profile'); setCompany(c); if(c?.base_currency) setBaseCurrency(c.base_currency); return c }catch{ return null } }
 useEffect(()=>{ if(user) refreshCompany(); else setCompany(null) },[!!user,user?.id])
 useEffect(()=>{ (async()=>{ try{ const r=await fetch('/api/v1/auth/refresh',{method:'POST',credentials:'include',headers:{'X-Requested-With':'XMLHttpRequest'}}); if(r.ok){const d=await r.json(); setToken(d.access_token); setUser(d.user)} }catch{} finally{setLoading(false)} })() },[])
 const login=async(email:string,password:string)=>{ const d=await api('/auth/login',{method:'POST',body:{email,password}}); setToken(d.access_token); setUser(d.user) }
 const logout=async()=>{ try{await api('/auth/logout',{method:'POST'})}catch{} setToken(null); setUser(null) }
 const hasPerm=(p:string)=> user && (user.permissions?.includes('*')||user.permissions?.includes(p))
 return <Ctx.Provider value={{user,loading,login,logout,hasPerm,company,refreshCompany}}>{children}</Ctx.Provider>
}
export const useAuth=()=>useContext(Ctx)
