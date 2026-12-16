// (TEST86-LITE) XRS Lite + XRS nas mascaras: o que o XRS tem que montar mesmo sem a mascara do combo marcar (Q = 960x540).
//  - mapa da pausa com zoom (parado + vg_sync_pan): o gmont tem o caminho do mapa; o Lite so copiava o N+1;
//  - minimapa girando (EXT[27] = MMAP): o retangulo do gmont [84,648) x [1772,2078) do 4K, com a borda da leitura bilinear do DM.
bool lt_xforce(ivec2 q) {
	int RW = max(int(ext.e[0]), 1), RH = max(int(ext.e[1]), 1);
	bool still = ext.e[2] < uint(RW * RH) / 4000u || ext.e[6] * 200u > uint(max(RW / 4, 1) * max(RH / 4, 1));
	if (still && ext.e[31] == 0x50414E31u) return true;
	return ext.e[27] == 0x4D4D4150u && q.x >= 20 && q.x <= 162 && q.y >= 442 && q.y <= 519;
}
