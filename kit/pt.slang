// Path tracer. Runs on the ray tracing cores of the graphics card (ray queries in a compute shader).
// VAR=1 builds the "change" pass: the same light paths, but every colour is carried twice (before / after the change).
struct Mat { float4 a, b, c, d, e, f, g, h; int4 t; float4 m; };
// a colour,type | b rough,metal,f0,texture repeats per metre | c wear,dirt,scratches,spots | d bump,detail,layer amount,layer rough
// e layer colour,layer sharpness | f under colour,under metal | g stain colour or absorption, stain amount | h changed colour,flag | t textures | m ior/translucency,frost,-,pattern
struct Inst { uint vo, io, mat; float seed; float scale; int glow; uint p0, p1; };
struct Lt { float4 pr, dk, I, J; };   // position,radius | direction,focus | power,kind | changed power
RaytracingAccelerationStructure tlas;
StructuredBuffer<float> V; StructuredBuffer<uint> Ix; StructuredBuffer<Inst> insts; StructuredBuffer<Mat> mats;
StructuredBuffer<float4> fd; StructuredBuffer<Lt> lights;
RWStructuredBuffer<float4> acc, aAlb, aNrm;
Texture2D<float4> env; SamplerState smp, smpE; Texture2D<float4> tx[NTEX];
static const float PI = 3.14159265;
#define CPOS fd[0].xyz
#define NLIGHT uint(fd[4].z)
#define FOG fd[4].w
#define CLAY (fd[8].x > .5)
#define GLOW(i) fd[24 + (i)]
#define GLOW2(i) fd[88 + (i)]
static uint rs;
float rnd() { rs = rs * 747796405u + 2891336453u; uint w = ((rs >> ((rs >> 28) + 4u)) ^ rs) * 277803737u; w = (w >> 22) ^ w; return float(w >> 8) / 16777216.; }
uint hsh(uint x) { x ^= x >> 16; x *= 0x7feb352du; x ^= x >> 15; x *= 0x846ca68bu; x ^= x >> 16; return x; }
float h3(int3 p) { uint h = uint(p.x) * 73856093u ^ uint(p.y) * 19349663u ^ uint(p.z) * 83492791u; return float(hsh(h) >> 8) / 16777216.; }
float noise(float3 p) { int3 i = int3(floor(p)); float3 f = frac(p); f = f * f * (3. - 2. * f);
  return lerp(lerp(lerp(h3(i), h3(i + int3(1,0,0)), f.x), lerp(h3(i + int3(0,1,0)), h3(i + int3(1,1,0)), f.x), f.y), lerp(lerp(h3(i + int3(0,0,1)), h3(i + int3(1,0,1)), f.x), lerp(h3(i + int3(0,1,1)), h3(i + int3(1,1,1)), f.x), f.y), f.z); }
float fbm(float3 p, int o) { float s = 0, a = .5, n = 0; for (int i = 0; i < o; i++) { s += a * noise(p); n += a; p = p * 2.03 + float3(17.1, 3.7, 9.2); a *= .5; } return s / n; }
float3 gradN(float3 p, float f, int o) { float e = .35 / f, c = fbm(p * f, o); return float3(fbm((p + float3(e,0,0)) * f, o) - c, fbm((p + float3(0,e,0)) * f, o) - c, fbm((p + float3(0,0,e)) * f, o) - c) / .35; }
float lum(float3 c) { return dot(c, float3(.2126, .7152, .0722)); }
float ss(float a, float b, float x) { return smoothstep(a, b, x); }
float3 clampL(float3 c, float m) { m *= fd[8].w; float l = lum(c); if (!(l < 1e9)) return float3(0); return l > m ? c * (m / l) : c; }
void basis(float3 n, out float3 t, out float3 b) { float s = n.z >= 0. ? 1. : -1., a = -1. / (s + n.z), c = n.x * n.y * a; t = float3(1. + s * n.x * n.x * a, s * c, -s * n.x); b = float3(c, s + n.y * n.y * a, -n.y); }
struct Hit { float t; uint i, p; float2 b; float3x4 o2w, w2o; };
bool trace(float3 o, float3 d, float tm, uint mask, out Hit h) {
  h = {}; RayQuery<RAY_FLAG_FORCE_OPAQUE> q; RayDesc r; r.Origin = o; r.Direction = d; r.TMin = 1e-5; r.TMax = tm; q.TraceRayInline(tlas, RAY_FLAG_NONE, mask, r); while (q.Proceed()) {}
  if (q.CommittedStatus() != COMMITTED_TRIANGLE_HIT) return false;
  h.t = q.CommittedRayT(); h.i = q.CommittedInstanceID(); h.p = q.CommittedPrimitiveIndex(); h.b = q.CommittedTriangleBarycentrics(); h.o2w = q.CommittedObjectToWorld3x4(); h.w2o = q.CommittedWorldToObject3x4(); return true; }
bool occ(float3 o, float3 d, float tm) { RayQuery<RAY_FLAG_FORCE_OPAQUE | RAY_FLAG_ACCEPT_FIRST_HIT_AND_END_SEARCH> q; RayDesc r; r.Origin = o; r.Direction = d; r.TMin = 1e-5; r.TMax = tm; q.TraceRayInline(tlas, RAY_FLAG_NONE, 1, r); while (q.Proceed()) {} return q.CommittedStatus() != COMMITTED_NOTHING; }
float3 vtx(uint k) { return float3(V[k], V[k + 1], V[k + 2]); }
float3 skyT(float3 d) { if (CLAY) return lerp(float3(.34,.33,.32), float3(.62,.68,.78), .5 + .5 * d.y); float s = fd[5].w; float3 r = float3(cos(s) * d.x + sin(s) * d.z, d.y, -sin(s) * d.x + cos(s) * d.z); return env.SampleLevel(smpE, float2(atan2(r.x, -r.z) / (2. * PI) + .5, acos(clamp(r.y, -1., 1.)) / PI), 0.).rgb; }
// ---------------------------------------------------------------- fog
float fogD(float y) { return FOG * (exp(-max(y - fd[6].w, -.5) / fd[6].z) + fd[7].w); }
float fogI(float3 o, float3 d, float t) { if (FOG <= 0.) return 0.; float a = FOG * exp(-max(o.y - fd[6].w, -.5) / fd[6].z), k = d.y / fd[6].z; float s = abs(k * t) < 1e-3 ? t : (1. - exp(-clamp(k * t, -20., 20.))) / k; return a * s + FOG * fd[7].w * t; }
float puffs(float3 p) { float s = 0; for (int i = 0; i < 4; i++) { float4 c = fd[12 + i * 2]; if (c.w > 0.) { float3 q = (p - c.xyz) / max(fd[13 + i * 2].xyz, float3(1e-3)); s += c.w * exp(-dot(q, q)) * (.2 + 1.6 * fbm(p * fd[13 + i * 2].w + float3(0, fd[3].w * .5, -fd[3].w * .3), 4)); } } return s; }
float hg(float c, float g) { return (1. - g * g) / (4. * PI * pow(max(1e-4, 1. + g * g - 2. * g * c), 1.5)); }
float phase(float c) { return .65 * hg(c, .72) + .35 * hg(c, -.05); }
// ---------------------------------------------------------------- lights: kind 0 ball, 1 lamp with direction, 2 sun; +4 = belongs to a glowing part (already visible)
float lpow(Lt l) {
#if VAR
  return max(lum(l.I.rgb), lum(l.J.rgb));
#else
  return lum(l.I.rgb);
#endif
}
bool lsamp(uint i, float3 p, out float3 wi, out float dist, out float3 Li, out float3 Lj) { Lt l = lights[i]; int k = int(l.I.w) & 3; float r = sqrt(rnd()), f = 2. * PI * rnd(); float3 t, b; float g;
  if (k == 2) { basis(l.dk.xyz, t, b); wi = normalize(l.dk.xyz + (t * cos(f) + b * sin(f)) * r * l.pr.w); dist = 1e4; g = 1; }
  else { float3 q; if (k == 1) { basis(l.dk.xyz, t, b); q = l.pr.xyz + (t * cos(f) + b * sin(f)) * r * l.pr.w; } else { float3 z = normalize(p - l.pr.xyz); basis(z, t, b); q = l.pr.xyz + (t * cos(f) + b * sin(f)) * r * l.pr.w + z * l.pr.w * .6; }
    float3 v = q - p; float d2 = dot(v, v); dist = sqrt(d2); wi = v / dist; g = 1. / max(d2, l.pr.w * l.pr.w * .4 + 1e-9); if (k == 1) g *= pow(max(0., dot(l.dk.xyz, -wi)), l.dk.w); }
  Li = l.I.rgb * g; Lj = l.J.rgb * g; return lpow(l) * g > 1e-7; }
uint pick(float3 p, float3 n, out float w) { float s = 0, best = 0; uint c = 0; for (uint i = 0; i < NLIGHT; i++) { Lt l = lights[i]; int k = int(l.I.w) & 3; float e;
    if (k == 2) e = lpow(l) * (max(0., dot(n, l.dk.xyz)) + .05); else { float3 v = l.pr.xyz - p; float d2 = dot(v, v) + l.pr.w * l.pr.w * .3; float3 wi = v / sqrt(d2); e = lpow(l) / d2; if (k == 1) e *= pow(max(0., dot(l.dk.xyz, -wi)), l.dk.w) + .01; e *= max(0., dot(n, wi)) + .08; }
    s += e; if (rnd() * s < e) { c = i; best = e; } } w = best > 0. ? s / best : 0.; return c; }
// lamps without a body are still visible in mirrors and glass
void bulbs(float3 o, float3 d, float tm, inout float3 A, inout float3 B) { for (uint i = 0; i < NLIGHT; i++) { Lt l = lights[i]; int k = int(l.I.w); float g = 0;
    if (k == 2) { float c = 1. - .5 * l.pr.w * l.pr.w; if (tm > 1e3 && dot(d, l.dk.xyz) > c) g = 1. / (PI * l.pr.w * l.pr.w); }
    else if (k == 0) { float3 v = l.pr.xyz - o; float b = dot(v, d); if (b > 0. && b < tm && dot(v, v) - b * b < l.pr.w * l.pr.w) g = 1. / (PI * l.pr.w * l.pr.w); }
    else if (k == 1) { float c = -dot(d, l.dk.xyz); if (c > .02) { float t = dot(l.pr.xyz - o, l.dk.xyz) / dot(d, l.dk.xyz); float3 q = o + d * t - l.pr.xyz; if (t > 0. && t < tm && dot(q, q) < l.pr.w * l.pr.w) g = pow(c, max(0., l.dk.w - 1.)) / (PI * l.pr.w * l.pr.w); } }
    A += l.I.rgb * g; B += l.J.rgb * g; } }
void inscatter(float3 o, float3 d, float tm, out float3 A, out float3 B) { A = float3(0); B = float3(0); float nf = fd[7].x, na = fd[7].y;
  { float s = 0, best = 0; uint c = 0; for (uint i = 0; i < NLIGHT; i++) { Lt l = lights[i]; float e; if ((int(l.I.w) & 3) == 2) e = lpow(l) * .5; else { float3 v = l.pr.xyz - o; float tc = clamp(dot(v, d), 0., tm); e = lpow(l) / max(length(v - d * tc), .03); } s += e; if (rnd() * s < e) { c = i; best = e; } }
    if (best > 0.) { float w = s / best, t, pdf; Lt l = lights[c];
      if ((int(l.I.w) & 3) == 2) { t = rnd() * tm; pdf = 1. / tm; }
      else { float3 v = l.pr.xyz - o; float dl = dot(v, d), D = max(length(v - d * dl), .02), a = atan(-dl / D), b = atan((tm - dl) / D), th = lerp(a, b, rnd()); t = clamp(dl + D * tan(th), 0., tm); pdf = D / ((b - a) * (D * D + (t - dl) * (t - dl))); }
      float3 p = o + d * t, wi, Li, Lj; float di;
      if (lsamp(c, p, wi, di, Li, Lj) && !occ(p, wi, di * .999 - .001)) { float n = lerp(1., .35 + 1.3 * fbm(p * nf + float3(fd[3].w * .10, -fd[3].w * .05, fd[3].w * .06), 4), na); float dn = fogD(p.y) * n + puffs(p); float g = w * dn * phase(dot(d, wi)) * exp(-fogI(o, d, t) - fogI(p, wi, min(di, 60.))) / pdf; A += Li * g; B += Lj * g; } } }
  { float t = rnd() * tm; float3 p = o + d * t; float z = 1. - 2. * rnd(), f = 2. * PI * rnd(), r = sqrt(1. - z * z); float3 w = float3(r * cos(f), abs(z), r * sin(f)); if (!occ(p, w, 9.)) { float3 k = skyT(w) * (fogD(p.y) * lerp(1., .45 + 1.1 * noise(p * nf * .7), na) * exp(-fogI(o, d, t)) * tm * .42); A += k * fd[5].rgb; B += k * fd[9].rgb; } } }
// ---------------------------------------------------------------- textures: seen from three sides, one side per ray
static int axSel; static float gLod;
void triSetup(float3 n) { float3 w = pow(abs(n), float3(5.)); float r = rnd() * (w.x + w.y + w.z); axSel = r < w.x ? 0 : r < w.x + w.y ? 1 : 2; }
float4 T3(int t, float3 p, float s) { float2 u = axSel == 0 ? p.zy : axSel == 1 ? p.xz : p.xy; uint w, h; tx[NonUniformResourceIndex(t)].GetDimensions(w, h); return tx[NonUniformResourceIndex(t)].SampleLevel(smp, u * s * float2(1, -1), log2(max(1., gLod * s * float(w)))); }
float3 triBump(float3 n, float3 tn, float k) { float3 u = axSel == 0 ? float3(0,0,1) : float3(1,0,0), v = axSel == 1 ? float3(0,0,1) : float3(0,1,0); float2 q = (tn.xy * 2. - 1.) * k; return normalize(n + (u - n * dot(u, n)) * q.x + (v - n * dot(v, n)) * q.y); }
float scratch(float3 p) { float s = 0; float2 u = axSel == 0 ? p.zy : axSel == 1 ? p.xz : p.xy; for (int k = 0; k < 3; k++) { float a = float(k) * 1.15 + .4, c = cos(a), z = sin(a); float2 q = float2(c * u.x + z * u.y, -z * u.x + c * u.y); q.y += .02 * noise(float3(q.x * 9., k, 7)); float l = noise(float3(q.x * 5., q.y * 420., k * 9.)), m = noise(float3(q.x * 3., q.y * 25., 40. + k)); s = max(s, ss(.86, .97, l) * ss(.5, .8, m)); } return s; }
struct Surf { float3 alb, alb2, n; float rough, metal, f0; float3 em, em2; int kind; float ior; float3 ab; }; // kind 0 solid, 1 thin glass, 2 clear body, 3 not there, 4 lets light through
Surf surf(Hit h, float3 rd, bool cheap, out float3 wp, out float3 ng) {
  Inst I = insts[h.i]; Mat M = mats[I.mat]; uint a = I.vo + Ix[I.io + h.p * 3] * 10, b = I.vo + Ix[I.io + h.p * 3 + 1] * 10, c = I.vo + Ix[I.io + h.p * 3 + 2] * 10; float3 w = float3(1. - h.b.x - h.b.y, h.b);
  float3 pa = vtx(a), pb = vtx(b), pc = vtx(c), op = pa * w.x + pb * w.y + pc * w.z; wp = mul(h.o2w, float4(op, 1)); float3x3 nm = (float3x3)h.w2o; ng = normalize(mul(cross(pb - pa, pc - pa), nm));
  float3 on = normalize(vtx(a + 3) * w.x + vtx(b + 3) * w.y + vtx(c + 3) * w.z), n = normalize(mul(on, nm)); int ty = int(M.a.w);
  float2 uv = float2(V[a + 6], V[a + 7]) * w.x + float2(V[b + 6], V[b + 7]) * w.y + float2(V[c + 6], V[c + 7]) * w.z; float e = V[a + 8] * w.x + V[b + 8] * w.y + V[c + 8] * w.z, cv = V[a + 9] * w.x + V[b + 9] * w.y + V[c + 9] * w.z;
  float3 sp = op * I.scale, os = sp * M.d.y + float3(I.seed * 7., I.seed * 3., I.seed * 5.);
  Surf s = {}; s.alb = M.a.rgb; s.alb2 = M.h.rgb; s.rough = M.b.x; s.metal = M.b.y; s.f0 = M.b.z; s.n = n; s.ior = M.m.x; s.ab = M.g.rgb;
  if (ty == 3) { int k = max(0, I.glow); float v = clamp(abs(dot(normalize(rd), n)), 0., 1.); float q = M.m.w > .5 ? .35 + .9 * v * v * v : .8 + .2 * v; s.em = M.a.rgb * GLOW(k).rgb * q; s.em2 = M.h.rgb * GLOW2(k).rgb * q; s.alb = s.alb2 = M.a.rgb * .1 + .02; s.rough = .25; s.metal = 0.; return s; }
  if (CLAY && ty != 1 && ty != 2) { if (ty == 4) { float al = tx[NonUniformResourceIndex(M.t.x)].SampleLevel(smp, uv, 1.).r; if (rnd() > al) { s.kind = 3; return s; } } float l = lum(M.a.rgb); s.alb = s.alb2 = lerp(float3(.16 + .5 * sqrt(l)), sqrt(max(M.a.rgb, float3(0))) * .75, .35) * (1. - .35 * cv); s.rough = .8; s.metal = 0; s.f0 = .03; return s; }
  gLod = (h.t * fd[1].w * 2. / fd[6].y + 1e-6) / max(.25, abs(dot(rd, n)));
  if (ty == 1) { s.kind = 1; if (cheap || CLAY) return s; float m = .004; if (M.m.y > 0.) m += ss(.52, .8, fbm(os * 38., 4) * .55 + fbm(os * 7., 3) * .45 + M.m.y * .25 - .05) * M.m.y * .45; if (M.c.z > 0.) { triSetup(on); m += scratch(os) * .2 * M.c.z; } if (rnd() < m) { s.kind = 0; s.alb = s.alb2 = float3(.72, .76, .80); s.rough = .7; s.metal = 0.; s.f0 = .04; } return s; }
  if (ty == 4) { float al = tx[NonUniformResourceIndex(M.t.x)].SampleLevel(smp, uv, cheap ? 2. : 0.).r; float wr = 1. - M.c.x * (1. - ss(.40, .52, fbm(os * 55., 4) * .6 + fbm(os * 9., 3) * .4 + .06)); if (rnd() > al * wr) { s.kind = 3; return s; } float q = cheap ? 1. : .7 + .5 * fbm(os * 30., 3); s.alb *= q; s.alb2 *= q; return s; }
  if (ty == 2) { s.kind = 2; if (M.m.w > .5) { float t = fd[3].w; float3 q = float3(wp.x, t * .55, wp.z) * M.m.z; float3 g = gradN(q + float3(t * .15, 0, 0), 1., cheap ? 2 : 4); s.n = normalize(n - float3(g.x, 0, g.z) * M.d.x); } else if (M.d.x > 0. && !cheap) { float3 g = gradN(os, 40., 2); s.n = normalize(n - mul(g - on * dot(g, on), nm) * M.d.x * .12); }
    if (M.m.y > 0. && !cheap && rnd() < ss(.45, .75, fbm(os * 26., 4)) * M.m.y) { s.kind = 0; s.alb = s.alb2 = float3(.80, .86, .92); s.rough = .45; s.metal = 0.; s.f0 = .04; } return s; }
  if (ty == 5) { float z = 1. - 2. * rnd(), f = 2. * PI * rnd(), r = sqrt(1. - z * z); s.n = normalize(-rd * .9 + float3(r * cos(f), r * sin(f), z)); ng = -rd; s.rough = 1.; return s; }
  // ---- solid. k = how much of the own colour is still there; needed to swap that colour later
  float3 k = float3(1), rest = float3(0); if (ty == 6) s.kind = 4;
  if (M.t.x >= 0) { triSetup(on); k = T3(M.t.x, sp + I.seed, M.b.w).rgb; }
  if (cheap) { float up = n.y, sm = ss(.3, .7, up) * min(1., M.d.z * 1.4); s.alb = lerp(M.a.rgb * k * .92, M.e.rgb, sm); s.alb2 = lerp(M.h.rgb * k * .92, M.e.rgb, sm); s.rough = lerp(max(s.rough, .22), M.d.w, sm); s.metal *= 1. - sm; return s; }
  float big = fbm(os * 4.5, 3), mid = fbm(os * 19., 4), fine = fbm(os * 85., 3), mic = fbm(os * 310., 2); if (M.t.x < 0) triSetup(on);
#define LAY(c, w) { float w_ = (w); k *= 1. - w_; rest = lerp(rest, (c), w_); }
  float sv = M.c.w; k *= lerp(1., (.62 + .75 * big) * (.84 + .32 * mid) * (.9 + .2 * mic), sv); float3 nn = on;
  if (M.t.z >= 0) s.rough = clamp(s.rough * (T3(M.t.z, sp + I.seed, M.b.w).r * 1.6 + .1), .04, 1.); if (M.t.w >= 0) s.metal *= T3(M.t.w, sp + I.seed, M.b.w).r;
  s.rough = clamp(s.rough * lerp(1., .55 + .5 * mid + .4 * fine, sv) + .08 * (mic - .5) * sv, .05, 1.);
  if (M.t.y >= 0) nn = triBump(nn, T3(M.t.y, sp + I.seed, M.b.w).rgb, 1.);
  if (M.d.x > 0.) { float3 g = gradN(os, 60., 3) + gradN(os, 210., 2) * .5; nn = normalize(nn - (g - on * dot(g, on)) * .25 * M.d.x); }
  float st = fbm(float3(os.x * 34., os.y * 3.2, os.z * 34.), 4), stain = M.g.w;
  if (M.c.x > 0.) { // edges lose their paint
    float e3 = e * e * e, f = e3 * .5 * M.c.x + e * .1 + (mid - .5) * .85 + (fine - .5) * .75 + (mic - .5) * .42 + (big - .5) * .5 - .53 + .05 * min(M.c.x, 1.); float ch = ss(0., .03, f), rim = ss(-.075, -.012, f);
    if (M.b.y > .5) { float p = e * .55 * min(M.c.x, 1.) * ss(.35, .6, mid); LAY(M.f.rgb, p) s.rough = lerp(s.rough, .28, p); }
    else { LAY(lerp(M.g.rgb, M.f.rgb * .4, .3) * (.6 + .8 * fine), rim * .8) s.rough = lerp(s.rough, .78, rim); LAY(M.f.rgb * (.7 + .5 * fine), ch) s.metal = lerp(s.metal, M.f.w * ss(.65, .4, fine), ch); s.rough = lerp(s.rough, .42 + .25 * fine, ch); } }
  if (stain > 0.) { float ox = ss(.66 - .3 * stain, .80 - .3 * stain, big * .45 + mid * .4 + fine * .15 + cv * .25 - e * .1), dr = ss(.56, .76, st) * ss(.4, .65, big + cv * .3) * .5; float q = max(ox, dr) * min(1., stain * 1.3); LAY(M.g.rgb * (.65 + .7 * fine), q * .85) s.metal *= 1. - q * .85; s.rough = lerp(s.rough, .82, q); float3 g = gradN(os, 60., 3); nn = normalize(nn - (g - on * dot(g, on)) * .22 * q); }
  if (M.c.z > 0.) { float z = scratch(os) * M.c.z; k *= 1. + .5 * z * (1. - s.metal); s.rough = lerp(s.rough, .55, z * .5); }
  if (M.c.y > 0.) { float gr = clamp(cv * .9 + ss(.44, .72, mid * .55 + big * .45) * .55 + ss(.5, .75, fine * .5 + st * .5) * .22, 0., 1.) * min(1.4, M.c.y); LAY(float3(.024, .021, .017), min(.92, gr * .66)) s.rough = lerp(s.rough, .82, min(1., gr * .7)); }
  s.n = normalize(mul(nn, nm));
  if (M.d.z > 0.) { // snow, dust, moss, sand on everything that faces up
    float up = s.n.y * .4 + n.y * .6, fz = fbm(os * 52., 4), fl = fbm(os * 8., 4), wd = .28 * (1. - M.e.w) + .02; float th = 1.02 - M.d.z; float sm = ss(th, th + wd, up * .75 + (fz - .5) * .55 + (fl - .5) * .5 + cv * .12 - e * .10); LAY(M.e.rgb * (.88 + .24 * fine), sm) s.rough = lerp(s.rough, M.d.w, sm); s.metal *= 1. - sm; float3 g = gradN(os, 140., 3); s.n = normalize(lerp(s.n, normalize(n - mul(g, nm) * .22), sm)); }
  s.alb = saturate(M.a.rgb * k + rest); s.alb2 = saturate(M.h.rgb * k + rest); return s; }
float D_(float a, float nh) { float a2 = a * a, d = nh * nh * (a2 - 1.) + 1.; return a2 / (PI * d * d); }
float G1(float a, float x) { float a2 = a * a; return 2. * x / (x + sqrt(a2 + (1. - a2) * x * x)); }
float3 vndf(float3 v, float a, float2 u) { float3 Vh = normalize(float3(a * v.x, a * v.y, v.z)); float l = Vh.x * Vh.x + Vh.y * Vh.y; float3 T1 = l > 0. ? float3(-Vh.y, Vh.x, 0) / sqrt(l) : float3(1, 0, 0), T2 = cross(Vh, T1); float r = sqrt(u.x), f = 2. * PI * u.y, t1 = r * cos(f), t2 = r * sin(f), s = .5 * (1. + Vh.z); t2 = (1. - s) * sqrt(max(0., 1. - t1 * t1)) + s * t2; float3 N = t1 * T1 + t2 * T2 + sqrt(max(0., 1. - t1 * t1 - t2 * t2)) * Vh; return normalize(float3(a * N.x, a * N.y, max(0., N.z))); }
#if VAR
#define ADD(x, y, m) { L += clampL(x, m); L2 += clampL(y, m); }
#else
#define ADD(x, y, m) { L += clampL(x, m); }
#endif
[shader("compute")] [numthreads(8, 8, 1)]
void render(uint3 gid : SV_DispatchThreadID) {
  int2 sz = int2(fd[6].xy), px = int2(gid.xy) + int2(0, int(fd[8].y)); if (px.x >= sz.x || px.y >= sz.y) return; int id = px.y * sz.x + px.x, spp = int(fd[4].x); uint pr = hsh(uint(id) * 1973u + uint(fd[8].z) * 9277u);
  float3 sumC = float3(0), sumA = float3(0), sumN = float3(0); float4 rot = float4(hsh(pr), hsh(pr + 1u), hsh(pr + 2u), hsh(pr + 3u)) / 4294967296.; int maxb = CLAY ? 5 : 14; float3 sumL2 = float3(0);
  for (int s = 0; s < spp; s++) { uint gi = uint(fd[4].y) + uint(s); rs = hsh(pr + hsh(gi * 26699u + 77u)); rnd();
    float4 q4 = frac(rot + float(gi % 4096u) * float4(.8566749, .7338919, .6287067, .5385973)); // evenly spread positions in the pixel and on the lens
    float r1 = 2. * q4.x, r2 = 2. * q4.y; float2 jt = float2(r1 < 1. ? sqrt(r1) - 1. : 1. - sqrt(2. - r1), r2 < 1. ? sqrt(r2) - 1. : 1. - sqrt(2. - r2)) * .75;
    float2 uv = (float2(px) + .5 + jt) / float2(sz) * 2. - 1.; uv.y = -uv.y; float tf = fd[1].w; float3 X = fd[1].xyz, Y = fd[2].xyz, Z = fd[3].xyz, d0 = normalize(X * uv.x * tf * float(sz.x) / float(sz.y) + Y * uv.y * tf - Z);
    float3 fp = CPOS + d0 * (fd[2].w / dot(d0, -Z)); float lr = sqrt(q4.z), la = 2. * PI * q4.w, seg = PI / 3.5, am = fmod(la, seg) - seg * .5; lr *= lerp(1., cos(seg * .5) / cos(am), .55); float3 o = CPOS + (X * cos(la) * .86 + Y * sin(la) * 1.08) * lr * fd[0].w, d = normalize(fp - o);
    float3 thr = float3(1), L = float3(0), aw = float3(1); bool spec = true, aov = false; float3 inAb = float3(-1); int dif = 0; float fm = fd[7].z;
#if VAR
    float3 thr2 = float3(1), L2 = float3(0);
#else
#define thr2 thr
#endif
    for (int b = 0; b < maxb; b++) { Hit h; bool ok = trace(o, d, 4000., b == 0 ? 0xfbu : 0xffu, h); float tm = ok ? h.t : 5000.;
      if (inAb.x < 0.) { if (FOG > 0. || fd[12].w > 0.) { float T = exp(-fogI(o, d, min(tm, fm))); if (spec && b < 4) { float3 A, B; inscatter(o, d, min(tm, fm), A, B); ADD(thr * A, thr2 * B, b == 0 ? 28. : 6.) } else { ADD(thr * (1. - T) * fd[5].rgb * .2 * skyT(float3(0, 1, 0)), thr2 * (1. - T) * fd[9].rgb * .2 * skyT(float3(0, 1, 0)), 6.) } thr *= T;
#if VAR
          thr2 *= T;
#endif
        } }
      else if (ok) { float3 T = exp(-inAb * h.t); thr *= T;
#if VAR
        thr2 *= T;
#endif
      }
      if (spec && b > 0 && NLIGHT > 0) { float3 A = float3(0), B = float3(0); bulbs(o, d, tm, A, B); ADD(thr * A, thr2 * B, 36.) }
      if (!ok) { float3 k = skyT(d); ADD(thr * k * fd[5].rgb, thr2 * k * fd[9].rgb, b == 0 ? 1e6 : 12.) if (!aov) { sumA += aw * .5; aov = true; } break; }
      float3 wp, ng; Surf f = surf(h, d, dif > 0, wp, ng); bool front = dot(ng, d) < 0.; float3 gn = front ? ng : -ng;
      if (f.kind == 3) { o = wp + d * 2e-5; continue; }
      if (f.kind == 1) { float3 n = dot(f.n, d) < 0. ? f.n : -f.n; float c = max(0., dot(n, -d)), F = .04 + .96 * pow(1. - c, 5.); F = 2. * F / (1. + F); if (rnd() < F) { d = reflect(d, n); if (dot(d, gn) < 0.) d = reflect(d, gn); o = wp + gn * 3e-5; } else { thr *= f.alb;
#if VAR
          thr2 *= f.alb2;
#endif
          o = wp + d * 3e-5; } continue; }
      if (f.kind == 2) { float3 n = dot(f.n, d) < 0. ? f.n : -f.n; if (dot(n, gn) <= .05) n = gn; float eta = front ? 1. / f.ior : f.ior, c = dot(n, -d), k = 1. - eta * eta * (1. - c * c), F = 1.; if (k > 0.) { float ct = sqrt(k), a = (eta * c - ct) / (eta * c + ct), p = (c - eta * ct) / (c + eta * ct); F = .5 * (a * a + p * p); }
        if (rnd() < F) { d = reflect(d, n); if (dot(d, gn) < 0.) d = reflect(d, gn); o = wp + gn * 3e-5; } else { d = normalize(eta * d + (eta * c - sqrt(max(k, 0.))) * n); o = wp - gn * 3e-5; inAb = front ? f.ab : float3(-1); } continue; }
      if (f.kind == 4 && rnd() < f.ior) { gn = -gn; f.n = dot(f.n, gn) < 0. ? -f.n : f.n; float3 dd = reflect(d, gn); thr *= f.alb; float r = sqrt(rnd()), q = 2. * PI * rnd(); // light from behind
#if VAR
        thr2 *= f.alb2;
#endif
        if (!aov) { sumA += aw * f.alb; sumN += -gn; aov = true; } float w; uint li = pick(wp, gn, w); float3 wi, Li, Lj; float di; float3 p2 = wp + gn * (3e-5 + 1e-5 * h.t);
        if (w > 0. && lsamp(li, p2, wi, di, Li, Lj)) { float nl = dot(gn, wi); if (nl > 0. && !occ(p2, wi, di * .999 - .001)) { float g = nl * w / PI * exp(-fogI(p2, wi, min(di, 60.))); ADD(thr * Li * g, thr2 * Lj * g, b == 0 ? 120. : 8.) } }
        float3 t, bt; basis(gn, t, bt); d = normalize(t * r * cos(q) + bt * r * sin(q) + gn * sqrt(max(0., 1. - r * r))); o = p2; spec = false; if (++dif > 4) break; continue; }
      inAb = float3(-1); float3 n = f.n; if (dot(n, gn) < 0.) n = -n; float nv = dot(n, -d); if (nv < .02) { n = normalize(n - d * (.04 - nv)); nv = max(.02, dot(n, -d)); }
      bool sharp = f.rough < .17; if (!aov) { if (sharp && f.metal > .9 && b < 3) { aw *= f.alb; sumN += n * .5; } else { sumA += aw * f.alb + min(f.em, float3(1)) * .5; sumN += n; aov = true; } }
      if (spec && lum(f.em + f.em2) > 0.) ADD(thr * f.em, thr2 * f.em2, b == 0 ? 1e4 : 36.)
      float3 F0 = lerp(float3(f.f0), f.alb, f.metal), dc = f.alb * (1. - f.metal), G0 = lerp(float3(f.f0), f.alb2, f.metal), gc = f.alb2 * (1. - f.metal); float a = max(.0025, f.rough * f.rough); wp += gn * (2e-5 + 1e-5 * h.t);
      if (NLIGHT > 0) { float w; uint li = pick(wp, n, w); float3 wi, Li, Lj; float di; if (w > 0. && lsamp(li, wp, wi, di, Li, Lj)) { float nl = dot(n, wi); if (nl > 0. && dot(gn, wi) > -.1 && !occ(wp, wi, di * .999 - .001)) { float3 hv = normalize(wi - d); float nh = max(0., dot(n, hv)), vh = max(0., dot(-d, hv)), fr = pow(1. - vh, 5.), sg = sharp ? 0. : D_(a, nh) * G1(a, nv) * G1(a, nl) / (4. * nv * nl); float3 F = F0 + (1. - F0) * fr, G = G0 + (1. - G0) * fr; float g = nl * w * exp(-fogI(wp, wi, min(di, 60.))); ADD(thr * (dc * (1. - F) / PI + F * sg) * Li * g, thr2 * (gc * (1. - G) / PI + G * sg) * Lj * g, b == 0 ? 120. : 8.) } } }
      float fr = pow(1. - nv, 5.); float3 Fv = F0 + (1. - F0) * fr, Gv = G0 + (1. - G0) * fr; float ls = lum(Fv), ld = lum(dc);
#if VAR
      ls = max(ls, lum(Gv)); ld = max(ld, lum(gc));
#endif
      float ps = clamp(ls / (ls + ld + 1e-4), .08, 1.); if (ld < .004) ps = 1.; float3 t, bt; basis(n, t, bt);
      if (rnd() < ps) { float3 v = float3(dot(-d, t), dot(-d, bt), nv), m = vndf(v, a, float2(rnd(), rnd())), l = reflect(-v, m); if (l.z <= 0.) break; float q = pow(1. - max(0., dot(v, m)), 5.), g = G1(a, l.z) / ps; thr *= (F0 + (1. - F0) * q) * g;
#if VAR
        thr2 *= (G0 + (1. - G0) * q) * g;
#endif
        d = normalize(t * l.x + bt * l.y + n * l.z); spec = sharp; if (!sharp) dif++; }
      else { float r = sqrt(rnd()), q = 2. * PI * rnd(); d = normalize(t * r * cos(q) + bt * r * sin(q) + n * sqrt(max(0., 1. - r * r))); thr *= dc * (1. - Fv) / (1. - ps);
#if VAR
        thr2 *= gc * (1. - Gv) / (1. - ps);
#endif
        spec = false; dif++; }
      if (dot(d, gn) <= 0.) d = normalize(d - gn * (dot(d, gn) - .02)); o = wp; if (dif > 5) break;
      if (b > 1) { float3 m = max(thr, thr2); float q = min(.96, max(m.x, max(m.y, m.z))); if (rnd() > q) break; thr /= q;
#if VAR
        thr2 /= q;
#endif
      } }
    if (any(isnan(L)) || any(isinf(L))) L = float3(0); sumC += L; if (!aov) sumA += aw * .5;
#if VAR
    if (any(isnan(L2)) || any(isinf(L2))) L2 = float3(0); sumL2 += L2;
#endif
  }
#if VAR
  sumN = sumL2;   // the change pass has no use for normals, that buffer carries the changed picture
#endif
  acc[id] += float4(sumC, spp); aAlb[id] += float4(sumA, spp); aNrm[id] += float4(sumN, spp); }
