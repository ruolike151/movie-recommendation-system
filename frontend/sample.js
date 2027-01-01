import { key } from "./api";
const films = `Contact|1997|Sci-Fi Drama
Before Sunrise|1995|Romance Drama
Fargo|1996|Crime Thriller
Toy Story|1995|Animation Comedy Children's
The English Patient|1996|War Romance
Vertigo|1958|Mystery Thriller
Blade Runner|1982|Sci-Fi Thriller
Roman Holiday|1953|Romance Comedy
Alien|1979|Horror Sci-Fi
The Lion King|1994|Animation Musical
Unforgiven|1992|Western Drama
Heat|1995|Action Crime
The Wizard of Oz|1939|Fantasy Musical
Hoop Dreams|1994|Documentary
The Maltese Falcon|1941|Film-Noir Mystery
Jurassic Park|1993|Adventure Sci-Fi
Casablanca|1942|Romance Drama
Apollo 13|1995|Drama Adventure`
  .split("\n")
  .map((line, i) => {
    const [title, releaseDate, g] = line.split("|");
    return { itemId: i + 1, title, releaseDate, genres: g.split(" ") };
  });
// Disposable UI fixtures only. No server, training or evaluation.
export async function sample(path, method, body) {
  const url = new URL(path, location.origin),
    p = url.pathname,
    q = url.searchParams;
  const db = JSON.parse(sessionStorage.samples || "[]");
  function save() {
    sessionStorage.samples = JSON.stringify(db);
  }
  if (body?.username) {
    const hash = String(
      new Uint8Array(
        await crypto.subtle.digest(
          "SHA-256",
          new TextEncoder().encode(body.password),
        ),
      ),
    );
    const account = db.find((x) => x.username === body.username);
    if (p.endsWith("register")) {
      if (account) throw Error("用户名已使用");
      db.push({
        username: body.username,
        hash,
        prefs: body.preferredGenres,
        ratings: {},
        fav: [],
      });
      save();
      return;
    }
    if (account?.hash !== hash) throw Error("请先注册，或检查用户名和密码");
    return { token: account.username };
  }
  const u = db.find((x) => x.username === sessionStorage[key]);
  if (p === "/auth/me")
    return { username: u.username, preferredGenres: u.prefs };
  if (p.startsWith("/dashboard")) {
    if (p.endsWith("metrics")) return { metrics: [] };
    const buckets = [1, 2, 3, 4, 5].map((rating, i) => ({
      rating,
      count: [7, 12, 24, 35, 19][i],
    }));
    const counts = {
      Drama: 38,
      Comedy: 24,
      "Sci-Fi": 22,
      Romance: 16,
      Adventure: 11,
      Crime: 8,
    };
    for (const x of db)
      for (const [id, r] of Object.entries(x.ratings)) {
        buckets[r - 1].count++;
        for (const g of films[id - 1].genres) counts[g] = (counts[g] || 0) + 1;
      }
    return {
      buckets,
      total: buckets.reduce((a, b) => a + b.count, 0),
      genres: Object.entries(counts)
        .map(([genre, count]) => ({ genre, count }))
        .sort((a, b) => b.count - a.count),
    };
  }
  if (p === "/recommendations") {
    const liked = films.find((f) => u.ratings[f.itemId] >= 4);
    const pref = liked?.genres || u.prefs;
    const matches = (f) => f.genres.some((g) => pref.includes(g));
    return {
      algo: "示例列表",
      items: films
        .filter((f) => !u.ratings[f.itemId])
        .sort((a, b) => matches(b) - matches(a))
        .slice(0, 10)
        .map((f, i) => ({
          itemId: f.itemId,
          title: f.title,
          score: (98 - i * 4) / 100,
          reason: matches(f)
            ? liked
              ? "因为你喜欢《" + liked.title + "》"
              : "符合你选择的 " + f.genres.find((g) => pref.includes(g))
            : "来自热门片单",
        })),
    };
  }
  if (p.startsWith("/movies/")) {
    const id = Number(p.split("/")[2]);
    if (!films[id - 1]) throw Error("未找到影片");
    if (method === "PUT" && body) u.ratings[id] = body.rating;
    else if (method !== "GET")
      u.fav =
        method === "PUT"
          ? [...new Set([id, ...u.fav])]
          : u.fav.filter((x) => x !== id);
    save();
    return {
      ...films[id - 1],
      myRating: u?.ratings[id],
      isFavorited: u?.fav.includes(id),
    };
  }
  const list = films.filter((f) =>
    p === "/me/favorites"
      ? u.fav.includes(f.itemId)
      : (!q.get("genre") || f.genres.includes(q.get("genre"))) &&
        f.title.toLowerCase().includes((q.get("keyword") || "").toLowerCase()),
  );
  if (p === "/me/favorites")
    list.sort((a, b) => u.fav.indexOf(a.itemId) - u.fav.indexOf(b.itemId));
  const start = (q.get("page") - 1) * 12;
  return { items: list.slice(start, start + 12), total: list.length };
}
