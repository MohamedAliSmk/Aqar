/** +201001234567 -> "0100 123 4567", the way people in Egypt write it. */
export function formatPhone(e164: string): string {
  const local = '0' + e164.replace(/^\+20/, '')
  return `${local.slice(0, 4)} ${local.slice(4, 7)} ${local.slice(7)}`
}
