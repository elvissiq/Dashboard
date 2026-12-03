import { DatePipe, DecimalPipe } from '@angular/common';
import { Component, OnInit, ViewChild, computed, inject, input, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router } from '@angular/router';
import {
  PoBreadcrumb,
  PoChartOptions,
  PoChartSerie,
  PoChartType,
  PoCheckboxGroupOption,
  PoDialogService,
  PoModalAction,
  PoModalComponent,
  PoModule,
  PoMultiselectOption,
  PoNotificationService,
  PoPageAction,
  PoSelectOption,
  PoTableAction,
  PoTableColumn,
} from '@po-ui/ng-components';
import { Analise, Api, Cliente, Comparacao, ItemAnalise, NovaAnalise, ResultadoAnalise, mensagemErro } from '../api';

const hoje = () => new Date().toISOString().slice(0, 10);
const inicioDoMes = () => hoje().slice(0, 8) + '01';
type Aba = 'analises' | 'comparar' | 'conexao';
type ItemGrafico = { tabela: string; nome: string; quantidade: number; inclusoes: number | null };
const porTabela = <T extends ItemGrafico>(itens: T[]) => [...itens].sort((a, b) => b.quantidade - a.quantidade).slice(0, 15);
const serieTabelas = (itens: ItemGrafico[]): PoChartSerie[] => {
  const top = porTabela(itens);
  const dica = '**{name}** - {seriesName}: {value}';
  const series: PoChartSerie[] = [{ label: 'Registros', data: top.map((i) => i.quantidade), color: '#0c9abe', tooltip: dica }];
  if (top.some((i) => i.inclusoes)) {
    series.push({ label: 'Inclusões no período', data: top.map((i) => i.inclusoes ?? 0), color: '#f2a93b', tooltip: dica });
  }
  return series;
};
const alturaBarras = (n: number) => Math.max(220, Math.min(n, 15) * 38 + 90);
/** Fatia de registros por tabela (top 6 + "Outras"), para o gráfico de rosca. */
const serieParticipacao = (itens: ItemGrafico[]): PoChartSerie[] => {
  const ord = [...itens].filter((i) => i.quantidade > 0).sort((a, b) => b.quantidade - a.quantidade);
  const total = ord.reduce((s, i) => s + i.quantidade, 0);
  const fatia = (label: string, data: number): PoChartSerie => ({
    label,
    data,
    tooltip: `**${label}**\n${fmt(data)} registros (${((data / (total || 1)) * 100).toLocaleString('pt-BR', { maximumFractionDigits: 1 })}%)`,
  });
  const top = ord.slice(0, 6).map((i) => fatia(`${i.tabela} - ${i.nome}`, i.quantidade));
  const resto = ord.slice(6).reduce((s, i) => s + i.quantidade, 0);
  return resto ? [...top, fatia('Outras', resto)] : top;
};
const fmt = (n: number) => Number(n ?? 0).toLocaleString('pt-BR');
const br = (iso: string) => (iso ? iso.slice(0, 10).split('-').reverse().join('/') : '');

@Component({
  selector: 'app-cliente',
  imports: [PoModule, FormsModule, DatePipe, DecimalPipe],
  templateUrl: './cliente.html',
  styleUrl: './cliente.css',
})
export class ClienteDetalhe implements OnInit {
  private api = inject(Api);
  private router = inject(Router);
  private aviso = inject(PoNotificationService);
  private dialogo = inject(PoDialogService);
  @ViewChild('modalItens', { static: true }) modalItens!: PoModalComponent;
  @ViewChild('modalResultado', { static: true }) modalResultado!: PoModalComponent;
  @ViewChild('modalNova', { static: true }) modalNova!: PoModalComponent;

  readonly id = input.required<string>();
  readonly cliente = signal<Cliente | null>(null);
  readonly analises = signal<Analise[]>([]);
  readonly aba = signal<Aba>('analises');

  readonly breadcrumb = computed<PoBreadcrumb>(() => ({
    items: [{ label: 'Clientes', link: '/clientes' }, { label: this.cliente()?.nome_fantasia ?? '...' }],
  }));
  readonly acoes: PoPageAction[] = [
    { label: 'Nova análise', icon: 'an an-play', action: () => this.abrirNova() },
    { label: 'Excluir cliente', icon: 'an an-trash', type: 'danger', action: () => this.excluirCliente() },
  ];

  readonly ultima = computed(() => this.analises()[0] ?? null);

  // ---------------------------------------------------------------- gráficos
  readonly tipoBarra = PoChartType.Bar;
  readonly tipoDonut = PoChartType.Donut;
  /** Itens da análise mais recente, usados nos gráficos por tabela. */
  readonly itensUltima = signal<ItemAnalise[]>([]);
  /** Total de registros por análise, em ordem cronológica (até 12). */
  readonly historicoCategorias = computed(() =>
    [...this.analises()].slice(0, 12).reverse().map((a) => `#${a.id} · ${br(a.criado_em).slice(0, 5)}`),
  );
  readonly historicoSerie = computed<PoChartSerie[]>(() => [
    {
      label: 'Registros',
      data: [...this.analises()].slice(0, 12).reverse().map((a) => a.total_registros),
      color: '#0c9abe',
    },
  ]);
  readonly tabelasUltimaCategorias = computed(() => porTabela(this.itensUltima()).map((i) => i.tabela));
  readonly tabelasUltimaSerie = computed<PoChartSerie[]>(() => serieTabelas(this.itensUltima()));
  readonly participacaoUltimaSerie = computed<PoChartSerie[]>(() => serieParticipacao(this.itensUltima()));
  readonly alturaUltima = computed(() => alturaBarras(this.itensUltima().length));
  readonly tabelasAbertasCategorias = computed(() => porTabela(this.itensAbertos()).map((i) => i.tabela));
  readonly tabelasAbertasSerie = computed<PoChartSerie[]>(() => serieTabelas(this.itensAbertos()));
  readonly alturaAbertas = computed(() => alturaBarras(this.itensAbertos().length));
  readonly tabelasResultadoCategorias = computed(() => porTabela(this.resultado()?.itens ?? []).map((i) => i.tabela));
  readonly tabelasResultadoSerie = computed<PoChartSerie[]>(() => serieTabelas(this.resultado()?.itens ?? []));
  readonly alturaResultado = computed(() => alturaBarras(this.resultado()?.itens.length ?? 0));

  // ---------------------------------------------------------------- análises realizadas
  readonly colunasAnalises: PoTableColumn[] = [
    { property: 'id', label: '#', width: '70px' },
    { property: 'criado_em', label: 'Realizada em', type: 'dateTime', format: 'dd/MM/yyyy HH:mm' },
    { property: 'periodo', label: 'Período' },
    { property: 'filial', label: 'Filial' },
    { property: 'modulosTexto', label: 'Módulos' },
    { property: 'total_tabelas', label: 'Tabelas', type: 'number' },
    { property: 'total_registros', label: 'Registros', type: 'number' },
    { property: 'descricao', label: 'Descrição' },
  ];
  readonly linhasAnalises = computed(() =>
    this.analises().map((a) => ({
      ...a,
      periodo: `${br(a.data_inicio)} a ${br(a.data_fim)}`,
      modulosTexto: (a.modulos ?? []).join(', '),
    })),
  );
  readonly acoesAnalises: PoTableAction[] = [
    { label: 'Ver tabelas', icon: 'an an-list-bullets', action: (a: Analise) => this.verItens(a) },
    { label: 'Excluir', icon: 'an an-trash', type: 'danger', action: (a: Analise) => this.excluirAnalise(a) },
  ];

  readonly analiseAberta = signal<Analise | null>(null);
  readonly itensAbertos = signal<ItemAnalise[]>([]);
  readonly colunasItens: PoTableColumn[] = [
    { property: 'tabela', label: 'Tabela', width: '90px' },
    { property: 'nome', label: 'Descrição' },
    { property: 'quantidade', label: 'Registros', type: 'number' },
    { property: 'inclusoes', label: 'Inclusões no período', type: 'number' },
  ];

  // ---------------------------------------------------------------- comparação
  selecionadas: number[] = [];
  base?: number;
  comparada?: number;
  readonly comparacao = signal<Comparacao | null>(null);
  readonly comparando = signal(false);
  readonly opcoesAnalises = computed<PoMultiselectOption[]>(() =>
    this.analises().map((a) => ({ value: a.id, label: a.rotulo })),
  );
  readonly opcoesBase = computed<PoSelectOption[]>(() =>
    (this.comparacao()?.analises ?? []).map((a) => ({ value: a.id, label: a.rotulo })),
  );
  readonly colunasVariacao: PoTableColumn[] = [
    { property: 'tabela', label: 'Tabela' },
    { property: 'base', label: 'Base', type: 'number' },
    { property: 'comparada', label: 'Comparada', type: 'number' },
    {
      property: 'variacao',
      label: 'Variação',
      type: 'number',
      color: (r: any) => (r.variacao > 0 ? 'color-11' : r.variacao < 0 ? 'color-07' : 'color-08'),
    },
    { property: 'pct', label: 'Variação %' },
  ];
  readonly linhasVariacao = computed(() =>
    (this.comparacao()?.variacao ?? []).map((v) => ({
      ...v,
      pct:
        v.variacao_pct === null
          ? v.base === null
            ? 'nova'
            : '—'
          : `${v.variacao_pct > 0 ? '+' : ''}${v.variacao_pct.toLocaleString('pt-BR', { maximumFractionDigits: 1 })}%`,
    })),
  );
  private readonly variacaoOrdenada = computed(() =>
    [...(this.comparacao()?.variacao ?? [])]
      .filter((v) => v.variacao)
      .sort((a, b) => Math.abs(b.variacao ?? 0) - Math.abs(a.variacao ?? 0))
      .slice(0, 15),
  );
  readonly categoriasVariacao = computed(() => this.variacaoOrdenada().map((v) => v.tabela));
  readonly serieVariacao = computed<PoChartSerie[]>(() => [
    { label: 'Variação de registros', data: this.variacaoOrdenada().map((v) => v.variacao ?? 0), color: '#0c9abe' },
  ]);
  readonly alturaVariacao = computed(() => alturaBarras(this.variacaoOrdenada().length));
  readonly variacaoTotal = computed(() => {
    const c = this.comparacao();
    return c ? c.total_comparada - c.total_base : 0;
  });
  readonly variacaoTotalPct = computed(() => {
    const c = this.comparacao();
    return c && c.total_base ? ((c.total_comparada - c.total_base) / c.total_base) * 100 : null;
  });
  readonly categorias = computed(() => (this.comparacao()?.analises ?? []).map((a) => {
      const [id, resto = ''] = a.rotulo.split(' · ');
      return `${id} · ${resto.slice(0, 5)}`;
    }));
  readonly tipoLinha = PoChartType.Line;
  readonly tipoColuna = PoChartType.Column;
  readonly serieTotal = computed<PoChartSerie[]>(() => {
    const c = this.comparacao();
    if (!c) return [];
    const totais = c.analises.map((_, i) => c.series.reduce((s, x) => s + (x.valores[i] ?? 0), 0));
    return [{ label: 'Total de registros', data: totais, color: '#0c9abe' }];
  });
  readonly seriesTabelas = computed<PoChartSerie[]>(() => {
    const c = this.comparacao();
    if (!c) return [];
    const ult = c.analises.length - 1;
    return [...c.series]
      .sort((a, b) => (b.valores[ult] ?? 0) - (a.valores[ult] ?? 0))
      .slice(0, 8)
      .map((s) => ({ label: s.tabela, data: s.valores.map((v) => v ?? 0) }));
  });
  readonly opcoesGrafico: PoChartOptions = { fillPoints: true, axis: { gridLines: 5 } } as PoChartOptions;

  // ---------------------------------------------------------------- nova análise
  readonly opcoesModulos = signal<PoCheckboxGroupOption[]>([]);
  form: NovaAnalise = {
    url_raiz: '',
    usuario: '',
    senha: '',
    filial: '',
    empresa: '',
    data_inicio: inicioDoMes(),
    data_fim: hoje(),
    modulos: [],
    descricao: '',
    criar_campos: false,
  };
  readonly executando = signal(false);
  readonly testando = signal(false);
  readonly acaoExecutar: PoModalAction = { label: 'Executar análise', action: () => this.executar() };
  readonly acaoCancelarNova: PoModalAction = { label: 'Cancelar', action: () => this.modalNova.close() };
  readonly senhaSalva = signal(false);
  readonly testeConexao = signal<{ ok: boolean; mensagem: string } | null>(null);
  readonly resultado = signal<ResultadoAnalise | null>(null);
  readonly erroAnalise = signal('');
  readonly pediuCriar = signal(false);
  readonly erroEmpresa = computed(() => (this.resultado()?.erros ?? []).some((e) => /empresa\/filial/i.test(e.mensagem)));
  readonly colunasResultado: PoTableColumn[] = [
    { property: 'tabela', label: 'Tabela', width: '90px' },
    { property: 'nome', label: 'Descrição' },
    { property: 'quantidade', label: 'Registros', type: 'number' },
    { property: 'inclusoes', label: 'Inclusões no período', type: 'number' },
    {
      property: 'situacao',
      label: 'Situação',
      type: 'label',
      labels: [
        { value: 'ok', label: 'Contada', color: 'color-11' },
        { value: 'criada', label: 'Campos criados', color: 'color-02' },
        { value: 'sem', label: 'Sem auditoria', color: 'color-08' },
      ],
    },
    { property: 'mensagem', label: 'Observação' },
  ];
  readonly linhasResultado = computed(() => {
    const r = this.resultado();
    if (!r) return [];
    return [
      ...r.itens.map((i) => ({ ...i, situacao: i.campos_criados ? 'criada' : 'ok' })),
      ...r.sem_auditoria.map((i) => ({ ...i, quantidade: null, inclusoes: null, situacao: 'sem' })),
    ].sort((a, b) => a.tabela.localeCompare(b.tabela));
  });
  readonly tituloResultado = computed(() => {
    if (this.erroAnalise()) return 'Não foi possível executar a análise';
    const r = this.resultado();
    if (!r) return 'Resultado';
    return r.analise_id ? `Análise #${r.analise_id} concluída` : 'Análise sem tabelas contadas';
  });
  readonly fecharResultado: PoModalAction = { label: 'Fechar', action: () => this.modalResultado.close() };
  readonly acaoSecundariaResultado = computed<PoModalAction | undefined>(() => {
    const r = this.resultado();
    if (this.erroAnalise()) {
      return { label: 'Revisar conexão', action: () => { this.modalResultado.close(); this.irPara('conexao'); } };
    }
    if (r?.sem_auditoria.length && !this.pediuCriar()) {
      return { label: 'Criar campos e rodar de novo', action: () => this.rodarCriando() };
    }
    if (r?.analise_id && this.analises().length > 1) {
      return { label: 'Ver comparação', action: () => { this.modalResultado.close(); this.irPara('comparar'); } };
    }
    return undefined;
  });
  readonly totalResultado = computed(() => (this.resultado()?.itens ?? []).reduce((s, i) => s + i.quantidade, 0));

  ngOnInit() {
    const id = Number(this.id());
    this.api.cliente(id).subscribe({
      next: (c) => {
        this.cliente.set(c);
        this.form.url_raiz = c.url_raiz ?? '';
        this.form.usuario = c.usuario_api ?? '';
        this.form.filial = c.filial ?? '';
        this.form.empresa = c.empresa ?? '';
        this.senhaSalva.set(!!c.senha_salva);
      },
      error: (e) => {
        this.aviso.error(mensagemErro(e));
        this.router.navigateByUrl('/clientes');
      },
    });
    this.api.modulos().subscribe((ms) => {
      this.opcoesModulos.set(ms.map((m) => ({ value: m.nome, label: `${m.nome} (${m.tabelas.length})` })));
    });
    this.carregarAnalises();
  }

  carregarAnalises(depois?: () => void) {
    this.api.analises(Number(this.id())).subscribe((l) => {
      this.analises.set(l);
      this.itensUltima.set([]);
      if (l.length) this.api.itensAnalise(l[0].cliente_id, l[0].id).subscribe((i) => this.itensUltima.set(i));
      // padrão da comparação: as 6 análises mais recentes
      this.selecionadas = l.slice(0, 6).map((a) => a.id);
      this.base = undefined;
      this.comparada = undefined;
      this.comparar();
      depois?.();
    });
  }

  // ---------------------------------------------------------------- ações
  /** Clique numa barra ou fatia: mostra "Tabela - Quantidade". */
  mostrarValor(e: { label?: string; data?: unknown; category?: string }) {
    const valor = fmt(Number(e?.data ?? 0));
    if (!e?.category) {
      this.aviso.information(`${e?.label ?? ''}: ${valor} registros`);
      return;
    }
    const itens: ItemGrafico[] = [...(this.resultado()?.itens ?? []), ...this.itensAbertos(), ...this.itensUltima()];
    const nome = itens.find((i) => i.tabela === e.category)?.nome;
    const rotulo = nome ? `${e.category} - ${nome}` : e.category;
    const serie = e.label && e.label !== 'Registros' ? ` (${e.label})` : '';
    this.aviso.information(`${rotulo}${serie}: ${valor}${serie ? '' : ' registros'}`);
  }

  verItens(a: Analise) {
    this.analiseAberta.set(a);
    this.itensAbertos.set([]);
    this.modalItens.open();
    this.api.itensAnalise(a.cliente_id, a.id).subscribe((i) => this.itensAbertos.set(i));
  }

  excluirAnalise(a: Analise) {
    this.dialogo.confirm({
      title: 'Excluir análise',
      message: `Excluir a análise #${a.id} (${br(a.data_inicio)} a ${br(a.data_fim)})? Isso não pode ser desfeito.`,
      literals: { confirm: 'Excluir', cancel: 'Cancelar' },
      confirm: () =>
        this.api.excluirAnalise(a.cliente_id, a.id).subscribe(() => {
          this.aviso.success('Análise excluída.');
          this.carregarAnalises();
        }),
    });
  }

  excluirCliente() {
    const c = this.cliente();
    if (!c) return;
    this.dialogo.confirm({
      title: 'Excluir cliente',
      message: `Excluir ${c.nome_fantasia} e todas as suas análises? Isso não pode ser desfeito.`,
      literals: { confirm: 'Excluir', cancel: 'Cancelar' },
      confirm: () =>
        this.api.excluirCliente(c.id).subscribe(() => {
          this.aviso.success('Cliente excluído.');
          this.router.navigateByUrl('/clientes');
        }),
    });
  }

  comparar() {
    if (this.selecionadas.length < 2) {
      this.comparacao.set(null);
      return;
    }
    this.comparando.set(true);
    this.api.comparacao(Number(this.id()), this.selecionadas, this.base, this.comparada).subscribe({
      next: (c) => {
        this.comparacao.set(c);
        this.base = c.base;
        this.comparada = c.comparada;
        this.comparando.set(false);
      },
      error: (e) => {
        this.comparando.set(false);
        this.aviso.error(mensagemErro(e));
      },
    });
  }

  mudarSelecao(ids: number[]) {
    this.selecionadas = ids ?? [];
    this.base = undefined;
    this.comparada = undefined;
    this.comparar();
  }

  conexaoPronta() {
    return !!(this.form.url_raiz && this.form.usuario && (this.form.senha || this.senhaSalva()));
  }

  testarConexao() {
    const f = this.form;
    if (!this.conexaoPronta()) {
      this.aviso.warning('Preencha a URL do REST, o usuário e a senha.');
      return;
    }
    this.testando.set(true);
    this.testeConexao.set(null);
    this.api
      .testarConexao(Number(this.id()), {
        url_raiz: f.url_raiz,
        usuario: f.usuario,
        senha: f.senha,
        empresa: f.empresa,
        filial: f.filial,
      })
      .subscribe({
        next: (r) => {
          this.testando.set(false);
          this.testeConexao.set(r);
          if (r.ok && f.senha) {
            this.senhaSalva.set(true);
            f.senha = '';
          }
        },
        error: (e) => {
          this.testando.set(false);
          this.testeConexao.set({ ok: false, mensagem: mensagemErro(e) });
        },
      });
  }

  abrirNova() {
    if (!this.conexaoPronta()) {
      this.aviso.warning('Preencha e teste a conexão com o Protheus antes da primeira análise.');
      this.irPara('conexao');
      return;
    }
    this.modalNova.open();
  }

  executar() {
    const f = this.form;
    if (!this.conexaoPronta()) {
      this.aviso.warning('Preencha a conexão antes de executar.');
      this.modalNova.close();
      this.irPara('conexao');
      return;
    }
    if (!f.modulos.length) {
      this.aviso.warning('Selecione pelo menos um módulo.');
      return;
    }
    this.modalNova.close();
    this.pediuCriar.set(f.criar_campos);
    this.executando.set(true);
    this.resultado.set(null);
    this.erroAnalise.set('');
    this.api.novaAnalise(Number(this.id()), f).subscribe({
      next: (r) => {
        this.executando.set(false);
        this.resultado.set(r);
        this.modalResultado.open();
        if (r.analise_id) {
          this.carregarAnalises();
        }
      },
      error: (e) => {
        this.executando.set(false);
        this.erroAnalise.set(mensagemErro(e));
        this.modalResultado.open();
      },
    });
  }

  exportarCsv() {
    const c = this.comparacao();
    if (!c) return;
    const n = (v: number | null) => (v === null ? '' : String(v).replace('.', ','));
    const linhas = [
      ['Tabela', 'Base', 'Comparada', 'Variação', 'Variação %'],
      ...c.variacao.map((v) => [v.tabela, n(v.base), n(v.comparada), n(v.variacao), n(v.variacao_pct)]),
    ];
    const csv = '\ufeff' + linhas.map((l) => l.map((x) => `"${String(x).replace(/"/g, '""')}"`).join(';')).join('\r\n');
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }));
    a.download = `comparacao-${this.cliente()?.cnpj ?? ''}-${c.base}-${c.comparada}.csv`;
    a.click();
    URL.revokeObjectURL(a.href);
  }

  rodarCriando() {
    this.dialogo.confirm({
      title: 'Criar campos de auditoria',
      message:
        'A zStampAPI vai criar S_T_A_M_P_ e I_N_S_D_T nas tabelas sem auditoria. Isso abre cada tabela em modo exclusivo, ' +
        'então ninguém pode estar usando. Só os registros incluídos ou alterados depois disso entram na contagem. Continuar?',
      literals: { confirm: 'Criar e rodar', cancel: 'Cancelar' },
      confirm: () => {
        this.modalResultado.close();
        this.form.criar_campos = true;
        this.executar();
      },
    });
  }

  irPara(aba: Aba) {
    this.aba.set(aba);
  }
}
