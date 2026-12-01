import {createClient} from '@supabase/supabase-js';
const url=import.meta.env.VITE_SUPABASE_URL,key=import.meta.env.VITE_SUPABASE_ANON_KEY,base=import.meta.env.VITE_API_URL?.replace(/\/$/,'');
export const configured=Boolean(url&&key&&base);
export const supabase=configured?createClient(url,key):null;
export async function request(path,method='GET',body){const {data:{session}}=await supabase.auth.getSession();if(!session)throw Error('Sign in required');const res=await fetch(base+'/api'+path,{method,headers:{Authorization:'Bearer '+session.access_token,'Content-Type':'application/json'},...(body?{body:JSON.stringify(body)}:{})});let data;try{data=await res.json()}catch{throw Error('Server is waking up. Please try again in a moment.')}if(!res.ok)throw Error(typeof data.detail==='string'?data.detail:Array.isArray(data.detail)?data.detail.map(x=>x.msg).join('; '):'Request failed. Check your input.');return data}
