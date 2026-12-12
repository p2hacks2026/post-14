// レスポンスを作る小さな部品

export const json = (obj, status = 200) =>
  new Response(JSON.stringify(obj), {
    status,
    headers: { "Content-Type": "application/json; charset=utf-8", "Cache-Control": "private, no-cache" },
  });

export const notFound = () => new Response("Not Found", { status: 404 });
