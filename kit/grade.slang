// Film look: glow around lights, lens vignette, film curve, colour, grain. Works on finished pictures, so it can be changed at any time.
Texture2D<float4> src; RWTexture2D<float4> dst; SamplerState smpE;
StructuredBuffer<float4> gIn; Texture2D<float4> lv[7]; RWStructuredBuffer<float4> gOut; StructuredBuffer<float4> gp;
// gp: 0 w,h,frame,levels | 1 exposure,contrast,saturation,warmth | 2 bloom,halation,vignette,grain | 3 black,letterbox,fade,sharpen | 4 tint shadows | 5 tint lights | 6 plain
uint hsh(uint x) { x ^= x >> 16; x *= 0x7feb352du; x ^= x >> 15; x *= 0x846ca68bu; x ^= x >> 16; return x; }
float h01(uint a, uint b) { return float(hsh(hsh(a) + b * 0x9E3779B9u) >> 8) / 16777216.; }
[shader("compute")] [numthreads(8, 8, 1)] void load(uint3 g : SV_DispatchThreadID) { uint2 s = uint2(gp[0].xy); if (all(g.xy < s)) dst[g.xy] = float4(min(gIn[g.y * s.x + g.x].rgb, float3(6e4)), 1); }
[shader("compute")] [numthreads(8, 8, 1)] void down(uint3 g : SV_DispatchThreadID) { uint w, h; dst.GetDimensions(w, h); if (g.x >= w || g.y >= h) return; float2 u = (float2(g.xy) + .5) / float2(w, h), p = .5 / float2(w, h); float4 c = float4(0); for (int j = -1; j <= 1; j++) for (int i = -1; i <= 1; i++) c += src.SampleLevel(smpE, u + float2(i, j) * p, 0) * ((i == 0 ? 2. : 1.) * (j == 0 ? 2. : 1.)); dst[g.xy] = c / 16.; }
float L(float3 c) { return dot(c, float3(.2126, .7152, .0722)); }
float3 curve(float3 c, float con, float sat) { // AgX film curve (approximation), then contrast around the middle
  float3 v = float3(.842479 * c.x + .0784336 * c.y + .0792237 * c.z, .0423283 * c.x + .878469 * c.y + .0791661 * c.z, .0423757 * c.x + .0784336 * c.y + .879143 * c.z);
  float3 x = saturate((log2(max(v, float3(1e-10))) + 12.47393) / 16.500069), x2 = x * x, x4 = x2 * x2; v = 15.5 * x4 * x2 - 40.14 * x4 * x + 31.96 * x4 - 6.868 * x2 * x + .4298 * x2 + .1191 * x - .00232;
  v = pow(max(v, float3(0)), float3(1. + .32 * con)); float l = L(v), n = max(0., lerp(l, l * l * (3. - 2. * l), .35 * con) - .010 * con) * (1. + .01 * con); v *= l > 1e-5 ? n / l : 0.; v = n + (v - n) * 1.24 * sat;
  return float3(1.19688 * v.x - .0980209 * v.y - .0990297 * v.z, -.0528969 * v.x + 1.1519 * v.y - .0989612 * v.z, -.0529716 * v.x - .0980435 * v.y + 1.15107 * v.z); }
[shader("compute")] [numthreads(8, 8, 1)] void grade(uint3 g : SV_DispatchThreadID) {
  float2 s = gp[0].xy; if (g.x >= uint(s.x) || g.y >= uint(s.y)) return; uint f = uint(gp[0].z); int id = int(g.y) * int(s.x) + int(g.x); float2 q = (float2(g.xy) + .5) / s, u = q * 2. - 1.;
  float r2 = u.x * u.x * .72 + u.y * u.y * .28; float3 c; if (gp[6].x > .5) { gOut[id] = float4(pow(saturate(1. - exp(-gIn[id].rgb * 1.9)), float3(1 / 2.2)), 1); return; }
  for (int k = 0; k < 3; k++) { float ca = 1. + float(k - 1) * .00055 * r2; c[k] = lv[0].SampleLevel(smpE, (u * ca + 1.) * .5, 0)[k]; }
  float sh = gp[3].w; if (sh > 0.) { float3 b = lv[1].SampleLevel(smpE, q, 0).rgb; c = max(float3(0), c + (c - b) * sh * .35); }
  static const float w[7] = {0., .22, .22, .20, .16, .12, .08}; float3 bl = float3(0), hl = float3(0); int n = int(gp[0].w); for (int l = 1; l < n; l++) { float3 z = lv[l].SampleLevel(smpE, q, 0).rgb; bl += z * w[l]; if (l == 4 || l == 5) hl += z * .5; }
  float B = .055 * gp[2].x; c = c * (1. - B) + bl * B; c += float3(.030, .0085, .0015) * gp[2].y * max(0., L(hl) - .10);
  c *= gp[1].x * (1. - .40 * gp[2].z * pow(r2, 1.25)); c *= lerp(float3(1), float3(1.10, 1., .84), gp[1].w); c = curve(c, gp[1].y, gp[1].z);
  float l = L(c); c *= lerp(gp[4].rgb, gp[5].rgb, smoothstep(.12, .75, l)); c = lerp(float3(gp[3].x), float3(1), c);
  #define NZ(i, j) (h01(uint(int(g.x) + (i) + 4000) * 73856093u ^ uint(int(g.y) + (j) + 4000) * 19349663u, f) - .5)
  float gr = NZ(0, 0) * .55 + (NZ(-1, 0) + NZ(1, 0) + NZ(0, -1) + NZ(0, 1)) * .22, ls = saturate(l), ga = gp[2].w * (.050 * sqrt(ls) * (1.15 - ls) + .006); uint sd = hsh(uint(id) + 77u * f); c += gr * ga + (float3(h01(sd, 1), h01(sd, 2), h01(sd, 3)) - .5) * ga * .25;
  c *= gp[3].z; float bar = gp[3].y; if (bar > 0. && abs(q.y - .5) > .5 * (s.x / s.y) / bar) c = float3(0); gOut[id] = float4(saturate(c) , 1); }
