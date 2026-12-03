#include "Totvs.ch"
#include "Protheus.ch"
#Include "RESTFUL.CH"
#Include "TopConn.ch"

/*/{Protheus.doc} zStampAPI
API REST usada pelo Dashboard Controle de Uso.
Conta os registros incluídos/alterados de uma tabela num período, usando os campos
de auditoria do DBAccess (S_T_A_M_P_ e I_N_S_D_T).

Parâmetros (query string):
  table       Alias da tabela (ex.: SA1)                      obrigatório
  data_inicio Data inicial dd/mm/aaaa                          obrigatório
  data_fim    Data final   dd/mm/aaaa                          obrigatório
  branch      Filial (opcional; filtra pelo xFilial da tabela)
  criar       "S" para criar os campos de auditoria quando não existirem (opcional)

Resposta (200):
  { "tabela": "SA1", "nome": "Clientes", "auditoria": true,
    "quantidade": 120, "inclusoes": 30, "campos_criados": false, "mensagem": "" }
  Quando a tabela não tem os campos: "auditoria": false, "quantidade": 0 e a mensagem explica.

@author Totvs Nordeste (Elvis Siqueira)
@since 28/04/2026
@history 03/12/2026, Elvis Siqueira, Valida os parâmetros (alias com 3 caracteres, datas dd/mm/aaaa e tabela no SX2) e devolve erro 400/404 com mensagem.
@history 03/12/2026, Elvis Siqueira, Verifica se a tabela tem os campos de auditoria S_T_A_M_P_/I_N_S_D_T e avisa quando não tem (auditoria: false).
@history 03/12/2026, Elvis Siqueira, Novo parâmetro 'criar' (S) que cria os campos de auditoria na tabela, em modo exclusivo.
@history 03/12/2026, Elvis Siqueira, Verifica os campos de auditoria direto no banco (TCStruct), pois o FieldPos não os enxerga; 'criar' vazio não cria mais os campos.
@history 03/12/2026, Elvis Siqueira, Retorno em JSON com tabela, nome, quantidade, inclusoes, auditoria, campos_criados e mensagem.
/*/

WSRestFul zStampAPI Description "Controle de Uso - contagem por S_T_A_M_P_" FORMAT APPLICATION_JSON

WSDATA company     AS CHARACTER OPTIONAL
WSDATA branch      AS CHARACTER OPTIONAL
WSDATA table       AS CHARACTER OPTIONAL
WSDATA data_inicio AS CHARACTER OPTIONAL
WSDATA data_fim    AS CHARACTER OPTIONAL
WSDATA criar       AS CHARACTER OPTIONAL

WSMethod GET Description "Contagem de registros incluídos/alterados" WSSYNTAX "/api/retail/v1/zStampAPI" PATH "/api/retail/v1/zStampAPI"
End WSRestFul

WSMethod GET WSReceive branch, table, data_inicio, data_fim, criar WSService zStampAPI
Local oJson    := JsonObject():New()
Local cTab     := Upper(AllTrim(IIf(Empty(::table), "", ::table)))
Local dIni     := zDataBR(::data_inicio)
Local dFim     := zDataBR(::data_fim)
Local cCriar   := Upper(AllTrim(IIf(Empty(::criar), "", ::criar)))
Local lCriar   := !Empty(cCriar) .And. cCriar $ "S|SIM|1|TRUE"
Local lStamp   := .F.
Local lInsDt   := .F.
Local lCriados := .F.
Local cMsgErro := ""

  ::SetContentType("application/json")

  // 1. Validação dos parâmetros (o alias entra no SQL, então só aceita 3 letras/números)
  If Len(cTab) <> 3 .Or. !zSoAlfaNum(cTab)
    SetRestFault(400, EncodeUTF8("Parâmetro 'table' inválido. Informe o alias com 3 caracteres, ex.: SA1."))
    Return .F.
  EndIf
  If Empty(dIni) .Or. Empty(dFim)
    SetRestFault(400, EncodeUTF8("Informe 'data_inicio' e 'data_fim' no formato dd/mm/aaaa."))
    Return .F.
  EndIf
  If !AliasInDic(cTab)
    SetRestFault(404, EncodeUTF8("Tabela " + cTab + " não existe no dicionário (SX2)."))
    Return .F.
  EndIf

  If !Empty(::branch)
    cFilAnt := PadR(::branch, Len(cFilAnt))
  EndIf

  oJson["tabela"]         := cTab
  oJson["nome"]           := EncodeUTF8(FWNoAccent(AllTrim(FWX2Nome(cTab))))
  oJson["quantidade"]     := 0
  oJson["inclusoes"]      := 0
  oJson["campos_criados"] := .F.
  oJson["mensagem"]       := ""

  // 2. A tabela tem os campos de auditoria?
  DbSelectArea(cTab)
  // O DBAccess esconde S_T_A_M_P_/I_N_S_D_T do FieldPos: verifica direto no banco
  lStamp := zTemCampo(cTab, "S_T_A_M_P_")
  lInsDt := zTemCampo(cTab, "I_N_S_D_T")

  // 3. Se não tem e foi pedido, tenta criar
  If !lStamp .And. lCriar
    lCriados := zCriaCampos(cTab, @cMsgErro)
    If lCriados
      DbSelectArea(cTab)
      lStamp := zTemCampo(cTab, "S_T_A_M_P_")
      lInsDt := zTemCampo(cTab, "I_N_S_D_T")
    EndIf
    oJson["campos_criados"] := lCriados .And. lStamp
  EndIf

  oJson["auditoria"] := lStamp

  If !lStamp
    If !Empty(cMsgErro)
      oJson["mensagem"] := EncodeUTF8("Tabela sem campos de auditoria. Não foi possível criar: " + cMsgErro)
    Else
      oJson["mensagem"] := EncodeUTF8("Tabela sem campos de auditoria (S_T_A_M_P_). Rode a criação dos campos para contabilizar.")
    EndIf
    ::SetResponse(oJson:ToJson())
    FreeObj(oJson)
    Return .T.
  EndIf

  If oJson["campos_criados"]
    oJson["mensagem"] := EncodeUTF8("Campos de auditoria criados agora. A contagem começa a partir das próximas inclusões/alterações.")
  EndIf

  // 4. Contagem
  oJson["quantidade"] := zConta(cTab, "S_T_A_M_P_", dIni, dFim, !Empty(::branch))
  If lInsDt
    oJson["inclusoes"] := zConta(cTab, "I_N_S_D_T", dIni, dFim, !Empty(::branch))
  EndIf

  ::SetResponse(oJson:ToJson())
  FreeObj(oJson)

Return .T.

/*/{Protheus.doc} zConta
Conta os registros não deletados com o campo de auditoria dentro do período.
/*/
Static Function zConta(cTab, cCampo, dIni, dFim, lFilial)
Local cQry    := ""
Local cAlias  := GetNextAlias()
Local cPrefix := IIf(SubStr(cTab, 1, 1) == "S", SubStr(cTab, 2, 2), cTab)
Local nTotal  := 0

  cQry := "SELECT COUNT(*) AS TOT_REG FROM " + RetSQLName(cTab)
  cQry += " WHERE D_E_L_E_T_ <> '*' "
  If lFilial
    cQry += " AND " + cPrefix + "_FILIAL = '" + xFilial(cTab) + "' "
  EndIf
  cQry += " AND " + cCampo + " BETWEEN '" + DToS(dIni) + " 00:00:00' AND '" + DToS(dFim) + " 23:59:59' "

  PlsQuery(cQry, cAlias)
  If (cAlias)->(!Eof())
    nTotal := (cAlias)->TOT_REG
  EndIf
  (cAlias)->(DbCloseArea())

Return nTotal

/*/{Protheus.doc} zTemCampo
Verifica no banco se a tabela física tem a coluna. O FieldPos não serve aqui, porque o
DBAccess esconde S_T_A_M_P_ e I_N_S_D_T da estrutura da tabela aberta.
/*/
Static Function zTemCampo(cTab, cCampo)
Local cTabSQL := RetSQLName(cTab)
Local aStru   := TCStruct(cTabSQL)
Local lTem    := AScan(aStru, {|x| AllTrim(Upper(x[1])) == cCampo}) > 0

  // Reserva: se o TCStruct não listar a coluna, tenta selecioná-la (falha se não existir)
  If !lTem
    lTem := TCSqlExec("SELECT " + cCampo + " FROM " + cTabSQL + " WHERE 1 = 0") >= 0
  EndIf

Return lTem

/*/{Protheus.doc} zCriaCampos
Cria S_T_A_M_P_ e I_N_S_D_T na tabela física.
Precisa abrir a tabela em modo exclusivo: falha se alguém estiver usando a tabela.
/*/
Static Function zCriaCampos(cTab, cMsgErro)
Local cTabSQL := RetSQLName(cTab)
Local lOk     := .F.
Local lOkStp  := .F.
Local lOkIns  := .F.

  lOkStp := (TCConfig("SETAUTOSTAMP = ON") == "OK") .And. (TCConfig("SETUSEROWSTAMP = ON") == "OK")
  lOkIns := (TCConfig("SETAUTOINSDT = ON") == "OK") .And. (TCConfig("SETUSEROWINSDT = ON") == "OK")

  If !lOkStp
    cMsgErro := "o DBAccess não permitiu ativar o S_T_A_M_P_ (verifique a versão do DBAccess)."
  Else
    If Select(cTab) > 0
      (cTab)->(DbCloseArea())
    EndIf

    USE (cTabSQL) ALIAS (cTab) EXCLUSIVE NEW VIA "TOPCONN"
    If !NetErr()
      TCRefresh(cTabSQL)
      (cTab)->(DbCloseArea())
      lOk := .T.
    Else
      cMsgErro := "a tabela está em uso por outro usuário (precisa de acesso exclusivo). Tente fora do horário de uso."
    EndIf
  EndIf

  TCConfig("SETAUTOSTAMP = OFF")
  TCConfig("SETUSEROWSTAMP = OFF")
  If lOkIns
    TCConfig("SETAUTOINSDT = OFF")
    TCConfig("SETUSEROWINSDT = OFF")
  EndIf

Return lOk

/*/{Protheus.doc} zDataBR
Converte dd/mm/aaaa em data sem depender do SET DATE do ambiente.
/*/
Static Function zDataBR(cData)
Local dRet := CToD("")

  cData := AllTrim(IIf(Empty(cData), "", cData))
  If Len(cData) == 10 .And. SubStr(cData, 3, 1) == "/" .And. SubStr(cData, 6, 1) == "/"
    dRet := SToD(SubStr(cData, 7, 4) + SubStr(cData, 4, 2) + SubStr(cData, 1, 2))
  EndIf

Return dRet

Static Function zSoAlfaNum(cTexto)
Local nI := 0

  For nI := 1 To Len(cTexto)
    If !(SubStr(cTexto, nI, 1) $ "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789")
      Return .F.
    EndIf
  Next nI

Return .T.
