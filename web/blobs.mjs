export async function binary(data, type) {
  const buf = Uint8Array.from(atob(data), c => c.charCodeAt(0))
  const stream = new Blob([buf]).stream().pipeThrough(new DecompressionStream("gzip"))
  return new Blob([await new Response(stream).arrayBuffer()], {type})
}
export async function blobURL(data,type) {return URL.createObjectURL(await binary(data,type))}
