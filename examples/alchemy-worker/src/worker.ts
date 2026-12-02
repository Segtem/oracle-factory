// El Worker: responde el commit que lo desplegó en /version y un saludo en el resto.
export default {
  async fetch(request: Request, env: { COMMIT: string }): Promise<Response> {
    if (new URL(request.url).pathname === "/version") {
      return new Response(env.COMMIT + "\n");
    }
    return new Response("Factory + Alchemy\n");
  },
};
