// BITSAGENDA TESTE CONCORRENCIA 22F21
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");

const codigo = fs.readFileSync(
    path.join(__dirname, "../js/agendamento.js"),
    "utf8"
);

function extrairFuncao() {
    const inicio = codigo.indexOf(
        "async function confirmarAgendamento()"
    );

    const fim = codigo.indexOf(
        "\nwindow.addEventListener(",
        inicio
    );

    assert.ok(inicio >= 0, "Funcao nao encontrada");
    assert.ok(fim > inicio, "Final da funcao nao encontrado");

    const declaracao = codigo.match(
        /let confirmacaoAgendamentoEmAndamento\s*=\s*false\s*;/
    );

    assert.ok(declaracao, "Controle de concorrencia ausente");

    return declaracao[0] + "\n" + codigo.slice(inicio, fim);
}

test("dois envios simultaneos geram uma requisicao", async () => {
    let rejeitarApi;
    let quantidadeRequisicoes = 0;

    const botao = {
        disabled: false,
        innerText: "Confirmar agendamento",
        setAttribute() {},
        removeAttribute() {}
    };

    const campos = {
        "cliente-nome": { value: "Cliente Teste" },
        "cliente-telefone": { value: "81999999999" },
        "btn-agendar": botao
    };

    const contexto = {
        console: { error() {} },
        tenantSlug: "tenant-teste",
        assinaturaTenantInativa: false,
        reserva: {
            servico: { id: 1, nome: "Servico", preco: 50 },
            profissional: { id: 2, nome: "Profissional" },
            data: "2026-10-30",
            horario: "10:00"
        },
        document: {
            getElementById(id) {
                return campos[id] || null;
            }
        },
        limparMensagem() {},
        exibirMensagem() {},
        erroEhAssinaturaInativa() { return false; },
        checkboxMarcado() { return false; },
        atualizarBotaoFinalizar() {},
        mostrarAvisoAssinaturaInativa() {},
        obterDetalheErroApi() {},
        apiRequest() {
            quantidadeRequisicoes++;

            return new Promise((resolve, reject) => {
                rejeitarApi = reject;
            });
        }
    };

    vm.createContext(contexto);
    vm.runInContext(extrairFuncao(), contexto);

    const primeira = vm.runInContext(
        "confirmarAgendamento()",
        contexto
    );

    const segunda = vm.runInContext(
        "confirmarAgendamento()",
        contexto
    );

    assert.equal(quantidadeRequisicoes, 1);
    assert.equal(botao.disabled, true);
    assert.equal(botao.innerText, "Confirmando...");

    // Promises de vm possuem outro construtor.
    assert.equal(typeof primeira.then, "function");
    assert.equal(typeof segunda.then, "function");

    // Simula falha de rede sem acessar a API real.
    rejeitarApi(new Error("Falha de rede simulada"));

    await Promise.all([primeira, segunda]);

    assert.equal(quantidadeRequisicoes, 1);
    assert.equal(botao.disabled, true);
    assert.equal(botao.innerText, "Confirmar Agendamento");

    // A falha libera o bloqueio para uma nova tentativa.
    const terceira = vm.runInContext(
        "confirmarAgendamento()",
        contexto
    );

    assert.equal(quantidadeRequisicoes, 2);
    assert.equal(botao.innerText, "Confirmando...");

    rejeitarApi(new Error("Segunda falha simulada"));
    await terceira;

    assert.equal(botao.innerText, "Confirmar Agendamento");
});


// BITSAGENDA TESTE SUCESSO 22F21
test("confirmacao bem-sucedida exibe comprovante uma vez", async () => {
    let resolverApi;
    let requisicoes = 0;
    let resets = 0;
    let comprovantes = 0;
    let ultimoComprovante = null;

    const atributos = new Map();

    const botao = {
        disabled: false,
        innerText: "Confirmar Agendamento",
        setAttribute(nome, valor) {
            atributos.set(nome, valor);
        },
        removeAttribute(nome) {
            atributos.delete(nome);
        }
    };

    const campos = {
        "cliente-nome": { value: "Cliente Teste" },
        "cliente-telefone": { value: "81999999999" },
        "btn-agendar": botao
    };

    const contexto = {
        console: { error() {} },
        tenantSlug: "tenant-teste",
        assinaturaTenantInativa: false,
        reserva: {
            servico: {
                id: 1,
                nome: "Servico Teste",
                preco: 50
            },
            profissional: {
                id: 2,
                nome: "Profissional Teste"
            },
            data: "2026-10-30",
            horario: "10:00"
        },
        document: {
            getElementById(id) {
                return campos[id] || null;
            }
        },
        limparMensagem() {},
        exibirMensagem() {},
        erroEhAssinaturaInativa() {
            return false;
        },
        checkboxMarcado() {
            return false;
        },
        mostrarAvisoAssinaturaInativa() {},
        obterDetalheErroApi() {},
        atualizarBotaoFinalizar() {
            botao.disabled = vm.runInContext(
                "confirmacaoAgendamentoEmAndamento",
                contexto
            );
        },
        criarDadosComprovantePublico(dados) {
            return {
                servico: "Servico Teste",
                profissional: "Profissional Teste",
                data: dados.data,
                horario: dados.horario,
                valor: "R$ 50,00"
            };
        },
        resetarFluxoAgendamento() {
            resets++;
        },
        mostrarEtapaPublica() {},
        exibirComprovanteAgendamentoPublico(dados) {
            comprovantes++;
            ultimoComprovante = dados;
        },
        apiRequest() {
            requisicoes++;

            return new Promise((resolve) => {
                resolverApi = resolve;
            });
        }
    };

    vm.createContext(contexto);
    vm.runInContext(extrairFuncao(), contexto);

    const primeira = vm.runInContext(
        "confirmarAgendamento()",
        contexto
    );

    const segunda = vm.runInContext(
        "confirmarAgendamento()",
        contexto
    );

    assert.equal(requisicoes, 1);
    assert.equal(botao.disabled, true);
    assert.equal(atributos.get("aria-busy"), "true");

    resolverApi({
        data: "2026-10-30",
        horario: "10:00"
    });

    await Promise.all([primeira, segunda]);

    assert.equal(requisicoes, 1);
    assert.equal(resets, 1);
    assert.equal(comprovantes, 1);

    assert.equal(
        ultimoComprovante.servico,
        "Servico Teste"
    );

    assert.equal(
        ultimoComprovante.profissional,
        "Profissional Teste"
    );

    assert.equal(
        ultimoComprovante.horario,
        "10:00"
    );

    assert.equal(
        ultimoComprovante.valor,
        "R$ 50,00"
    );

    assert.equal(atributos.has("aria-busy"), false);

    assert.equal(
        vm.runInContext(
            "confirmacaoAgendamentoEmAndamento",
            contexto
        ),
        false
    );
});
