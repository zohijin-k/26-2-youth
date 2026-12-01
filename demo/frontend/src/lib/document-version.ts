/** Opaque immutable file identity, never an authorization credential. */
export type DocumentSource = { document_id: number; document_version?: string }
export const DOCUMENT_REFRESH_COPY = '서류의 최신 버전을 확인하지 못했습니다. 목록을 다시 확인한 뒤 현재 원본을 확인해 주세요.'
export function validDocumentVersion(value: unknown): value is string {
  return typeof value === 'string' && /^[a-f0-9]{64}$/.test(value)
}
export function sameDocumentSource(before: DocumentSource | null, after: DocumentSource | null): boolean {
  return !!before && !!after && before.document_id === after.document_id && validDocumentVersion(before.document_version) && before.document_version === after.document_version
}
