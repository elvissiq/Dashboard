import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

export type Tema = 'Sistema' | 'Claro' | 'Escuro';

export interface Usuario {
  email: string;
  nome: string;
  foto: string | null;
  tema: Tema;
}

export interface Cliente {
  id: number;
  cnpj: string;
  cnpj_formatado: string;
  nome_fantasia: string;
  razao_social: string;
  municipio?: string;
  uf?: string;
  url_raiz?: string;
  usuario_api?: string;
  filial?: string;
  empresa?: string;
  senha_salva?: boolean;
  total_analises?: number;
  ultima_analise?: string | null;
  criado_em?: string;
}

export interface DadosCnpj {
  cnpj: string;
  cnpj_formatado: string;
  razao_social: string;
  nome_fantasia: string;
  situacao: string;
  municipio: string;
  uf: string;
}

export interface ConsultaCnpj {
  existente?: Cliente;
  dados?: DadosCnpj;
  aviso?: string;
}

export interface Analise {
  id: number;
  cliente_id: number;
  data_inicio: string;
  data_fim: string;
  filial: string;
  modulos: string[];
  descricao: string;
  criado_em: string;
  criado_por: string;
  total_registros: number;
  total_tabelas: number;
  rotulo: string;
}

export interface ItemAnalise {
  analise_id: number;
  tabela: string;
  nome: string;
  quantidade: number;
  inclusoes: number | null;
}

export interface ResultadoTabela {
  tabela: string;
  nome: string;
  quantidade: number;
  inclusoes: number | null;
  auditoria: boolean;
  campos_criados: boolean;
  mensagem: string;
}

export interface ResultadoAnalise {
  analise_id: number | null;
  itens: ResultadoTabela[];
  sem_auditoria: ResultadoTabela[];
  criadas: ResultadoTabela[];
  erros: { tabela: string; mensagem: string }[];
}

export interface NovaAnalise {
  url_raiz: string;
  usuario: string;
  senha: string;
  filial: string;
  empresa: string;
  data_inicio: string;
  data_fim: string;
  modulos: string[];
  descricao: string;
  criar_campos: boolean;
}

export interface Comparacao {
  analises: { id: number; rotulo: string }[];
  base: number;
  comparada: number;
  total_base: number;
  total_comparada: number;
  variacao: {
    tabela: string;
    base: number | null;
    comparada: number | null;
    variacao: number | null;
    variacao_pct: number | null;
  }[];
  series: { tabela: string; valores: (number | null)[] }[];
}

@Injectable({ providedIn: 'root' })
export class Api {
  private http = inject(HttpClient);

  me(): Observable<Usuario> {
    return this.http.get<Usuario>('/api/me');
  }
  salvarTema(tema: Tema) {
    return this.http.put<{ tema: Tema }>('/api/me/tema', { tema });
  }
  logout() {
    return this.http.post('/api/auth/logout', {});
  }
  modulos() {
    return this.http.get<{ nome: string; tabelas: string[] }[]>('/api/modulos');
  }
  clientes(busca = '') {
    return this.http.get<Cliente[]>('/api/clientes', { params: new HttpParams().set('busca', busca) });
  }
  cliente(id: number) {
    return this.http.get<Cliente>(`/api/clientes/${id}`);
  }
  consultarCnpj(cnpj: string) {
    return this.http.get<ConsultaCnpj>(`/api/cnpj/${encodeURIComponent(cnpj.replace(/[^0-9A-Za-z]/g, ''))}`);
  }
  criarCliente(dados: Partial<DadosCnpj>) {
    return this.http.post<Cliente>('/api/clientes', dados);
  }
  excluirCliente(id: number) {
    return this.http.delete(`/api/clientes/${id}`);
  }
  analises(clienteId: number) {
    return this.http.get<Analise[]>(`/api/clientes/${clienteId}/analises`);
  }
  itensAnalise(clienteId: number, analiseId: number) {
    return this.http.get<ItemAnalise[]>(`/api/clientes/${clienteId}/analises/${analiseId}`);
  }
  excluirAnalise(clienteId: number, analiseId: number) {
    return this.http.delete(`/api/clientes/${clienteId}/analises/${analiseId}`);
  }
  novaAnalise(clienteId: number, dados: NovaAnalise) {
    return this.http.post<ResultadoAnalise>(`/api/clientes/${clienteId}/analises`, dados);
  }
  testarConexao(clienteId: number, dados: { url_raiz: string; usuario: string; senha: string; empresa: string; filial: string }) {
    return this.http.post<{ ok: boolean; mensagem: string }>(`/api/clientes/${clienteId}/conexao/testar`, dados);
  }
  comparacao(clienteId: number, ids: number[], base?: number, comparada?: number) {
    let params = new HttpParams().set('ids', ids.join(','));
    if (base) params = params.set('base', base);
    if (comparada) params = params.set('comparada', comparada);
    return this.http.get<Comparacao>(`/api/clientes/${clienteId}/comparacao`, { params });
  }
}

/** Extrai a mensagem de erro que a API devolve em `detail`. */
export function mensagemErro(e: any): string {
  const d = e?.error?.detail;
  if (typeof d === 'string') return d;
  if (Array.isArray(d)) return d.map((x: any) => x.msg).join('; ');
  if (e?.status === 0) return 'Sem conexão com o servidor.';
  return e?.message ?? 'Erro inesperado.';
}
