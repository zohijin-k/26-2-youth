import assert from 'node:assert/strict'
import test from 'node:test'
import { deleteDocument } from '../src/api.ts'
import { slotChange, mutationError } from '../src/lib/applicant-mutation.ts'
import { sameDocumentSource } from '../src/lib/document-version.ts'

test('delete fails closed before transport without a valid observed document version',async()=>{
 const original=globalThis.fetch;let posts=0
 globalThis.fetch=async()=>{posts++;return new Response('{"deleted":"8"}',{status:200})}
 try{
  for(const version of [undefined,'', 'not-a-version']) await assert.rejects(deleteDocument(7,8,version), (error:unknown)=>typeof error==='object'&&error!==null&&'status' in error&&error.status===428)
  assert.equal(posts,0)
 }finally{globalThis.fetch=original}
})
test('delete uses the exact displayed version as a conditional request',async()=>{
 const original=globalThis.fetch;let headers:Headers|undefined
 const version='a'.repeat(64)
 globalThis.fetch=async(_path,init)=>{headers=new Headers(init?.headers);return new Response('{"deleted":"8"}',{status:200})}
 try{await deleteDocument(7,8,version);assert.equal(headers?.get('If-Match'),`"${version}"`)}finally{globalThis.fetch=original}
})
test('same SQLite id with a changed file version is a changed server slot',()=>{
 const old='a'.repeat(64),next='b'.repeat(64)
 assert.equal(slotChange(8,[{document_id:8,document_version:next}],old),'changed')
 assert.equal(slotChange(8,[{document_id:8,document_version:old}],old),'unchanged')
})

test('local preview cannot be attributed to a reused ID or unversioned metadata',()=>{
 const seen={document_id:8,document_version:'a'.repeat(64)}
 assert.equal(sameDocumentSource(seen,{document_id:8,document_version:'b'.repeat(64)}),false)
 assert.equal(sameDocumentSource(seen,{document_id:8}),false)
 assert.equal(sameDocumentSource(seen,{...seen}),true)
 for(const status of [412,428]) assert.match(mutationError({status,message:'SECRET SQL'},''),/목록을 다시 확인/)
})
