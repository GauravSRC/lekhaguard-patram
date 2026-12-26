import {createClient} from "npm:@supabase/supabase-js@2"
Deno.serve(async request=>{
const token=Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")
if(!token||request.headers.get("authorization")!=="Bearer "+token)return new Response(null,{status:403})
const db=createClient(Deno.env.get("SUPABASE_URL")!,token)
const jobs=await db.from("jobs").select("id,owner_id").lt("expires_at",new Date().toISOString()).limit(100)
if(jobs.error)return new Response(null,{status:500})
for(const j of jobs.data){
const files=["input","1.png","2.png","3.png","4.png","5.png"].map(f=>j.owner_id+"/"+j.id+"/"+f)
const result=await db.storage.from("bills").remove(files)
if(!result.error)await db.from("jobs").delete().eq("id",j.id)
}
await db.from("job_usage").delete().lt("day",new Date(Date.now()-86400000).toISOString().slice(0,10))
return new Response(null,{status:204})
})
