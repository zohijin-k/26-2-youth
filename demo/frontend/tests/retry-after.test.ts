import assert from 'node:assert/strict'
import test from 'node:test'
import { uploadDocument, fetchPrograms } from '../src/api.ts'
import { mutationError } from '../src/lib/applicant-mutation.ts'
class RetryRequest {
 static latest: RetryRequest
 status=503;response={detail:'SYNTHETIC private diagnostic'};responseText=JSON.stringify(this.response)
 upload={};timeout=0;onload?:()=>void;onerror?:()=>void;onabort?:()=>void;ontimeout?:()=>void
 constructor(){RetryRequest.latest=this}
 open(){} send(){} abort(){this.onabort?.()}
 getResponseHeader(name:string){return name.toLowerCase()==='retry-after'?'7':null}
}
test('503 multipart Retry-After reaches applicant guidance without leaking response detail',async()=>{
 const original=globalThis.XMLHttpRequest;globalThis.XMLHttpRequest=RetryRequest as unknown as typeof XMLHttpRequest
 try{
  const pending=uploadDocument(7,'resident_abstract',new File(['synthetic'],'synthetic.pdf'),'',{signal:new AbortController().signal,onProgress:()=>{},onSent:()=>{}})
  RetryRequest.latest.onload?.()
  await assert.rejects(pending,(error:unknown)=>{
   assert.equal((error as {retryAfterSeconds?:number}).retryAfterSeconds,7)
   assert.match(mutationError(error,''),/7초/)
   assert.doesNotMatch(mutationError(error,''),/SYNTHETIC|private|diagnostic/)
   return true
  })
 }finally{globalThis.XMLHttpRequest=original}
})
for(const [header,expected] of [['5',5],['Tue, 01 Dec 2026 15:00:09 GMT',9],['invalid',null],['-2',null]] as const){
 test(`fetch errors preserve parsed Retry-After ${header}`,async()=>{
  const original=globalThis.fetch;const now=Date.now;Date.now=()=>Date.parse('2026-12-01T15:00:00Z')
  globalThis.fetch=async()=>new Response('{"detail":"SYNTHETIC private diagnostic"}',{status:503,headers:{'Retry-After':header}})
  try{await assert.rejects(fetchPrograms(),(error:unknown)=>{assert.equal((error as {retryAfterSeconds?:number|null}).retryAfterSeconds,expected);return true})}
  finally{globalThis.fetch=original;Date.now=now}
 })
}
