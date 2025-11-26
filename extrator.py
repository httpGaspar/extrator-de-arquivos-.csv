#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Extrator de Tabelas PDF para CSV
Extrai tabelas de um arquivo PDF e salva cada uma como arquivo CSV individual
Ignora tabelas marcadas como 'Situação: excluída'
"""

import os
import re
import pandas as pd
import tabula
import pdfplumber
from typing import List, Tuple
import logging

# Configuração de logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class ExtratorTabelasPDF:
    def __init__(self, caminho_pdf: str, pasta_saida: str = "tabelas_extraidas"):
        """
        Inicializa o extrator de tabelas
        
        Args:
            caminho_pdf: Caminho para o arquivo PDF
            pasta_saida: Pasta onde serão salvos os arquivos CSV
        """
        self.caminho_pdf = caminho_pdf
        self.pasta_saida = pasta_saida
        self.tabelas_excluidas = []
        self.tabelas_extraidas = []
        
        # Cria pasta de saída se não existir
        if not os.path.exists(self.pasta_saida):
            os.makedirs(self.pasta_saida)
    
    def detectar_tabelas_excluidas(self) -> List[int]:
        """
        Detecta quais páginas contêm tabelas marcadas como 'Situação: excluída'
        
        Returns:
            Lista com números das páginas que contêm tabelas excluídas
        """
        paginas_excluidas = []
        
        try:
            with pdfplumber.open(self.caminho_pdf) as pdf:
                for i, pagina in enumerate(pdf.pages, 1):
                    texto = pagina.extract_text()
                    if texto and "situação: excluída" in texto.lower():
                        paginas_excluidas.append(i)
                        logger.info(f"Página {i}: Tabela marcada como excluída")
                        
                        # Extrai o nome/título da tabela excluída para log
                        linhas = texto.split('\n')
                        for linha in linhas:
                            if "situação: excluída" in linha.lower():
                                self.tabelas_excluidas.append({
                                    'pagina': i,
                                    'titulo': linha.strip()
                                })
                                break
        
        except Exception as e:
            logger.error(f"Erro ao detectar tabelas excluídas: {e}")
        
        return paginas_excluidas
    
    def extrair_titulo_tabela(self, pagina_num: int) -> str:
        """
        Extrai o título da tabela da página especificada
        
        Args:
            pagina_num: Número da página
            
        Returns:
            Título da tabela ou nome padrão
        """
        try:
            with pdfplumber.open(self.caminho_pdf) as pdf:
                if pagina_num <= len(pdf.pages):
                    pagina = pdf.pages[pagina_num - 1]
                    texto = pagina.extract_text()
                    
                    if texto:
                        linhas = texto.split('\n')
                        # Procura por padrões comuns de títulos de tabela
                        for linha in linhas[:10]:  # Verifica as primeiras 10 linhas
                            linha = linha.strip()
                            if linha and len(linha) > 10 and not linha.startswith('Página'):
                                # Remove caracteres especiais para nome de arquivo
                                titulo_limpo = re.sub(r'[<>:"/\\|?*]', '_', linha)
                                titulo_limpo = re.sub(r'\s+', '_', titulo_limpo)
                                return titulo_limpo[:100]  # Limita tamanho
        
        except Exception as e:
            logger.warning(f"Erro ao extrair título da página {pagina_num}: {e}")
        
        return f"tabela_pagina_{pagina_num}"
    
    def extrair_tabelas_pagina(self, pagina_num: int) -> List[pd.DataFrame]:
        """
        Extrai tabelas de uma página específica
        
        Args:
            pagina_num: Número da página
            
        Returns:
            Lista de DataFrames com as tabelas encontradas
        """
        tabelas = []
        
        try:
            # Usa tabula para extrair tabelas
            dfs = tabula.read_pdf(
                self.caminho_pdf,
                pages=pagina_num,
                multiple_tables=True,
                pandas_options={'header': 0}
            )
            
            for df in dfs:
                if not df.empty:
                    # Limpa dados vazios e melhora formatação
                    df = df.dropna(how='all', axis=0)  # Remove linhas completamente vazias
                    df = df.dropna(how='all', axis=1)  # Remove colunas completamente vazias
                    
                    if not df.empty:
                        tabelas.append(df)
        
        except Exception as e:
            logger.warning(f"Erro ao extrair tabelas da página {pagina_num}: {e}")
            
            # Tenta método alternativo com pdfplumber
            try:
                with pdfplumber.open(self.caminho_pdf) as pdf:
                    if pagina_num <= len(pdf.pages):
                        pagina = pdf.pages[pagina_num - 1]
                        tabelas_encontradas = pagina.extract_tables()
                        
                        for tabela in tabelas_encontradas:
                            if tabela:
                                df = pd.DataFrame(tabela[1:], columns=tabela[0])
                                df = df.dropna(how='all', axis=0)
                                df = df.dropna(how='all', axis=1)
                                
                                if not df.empty:
                                    tabelas.append(df)
            
            except Exception as e2:
                logger.error(f"Erro no método alternativo para página {pagina_num}: {e2}")
        
        return tabelas
    
    def salvar_csv(self, df: pd.DataFrame, nome_arquivo: str):
        """
        Salva DataFrame como arquivo CSV
        
        Args:
            df: DataFrame para salvar
            nome_arquivo: Nome do arquivo (sem extensão)
        """
        try:
            caminho_completo = os.path.join(self.pasta_saida, f"{nome_arquivo}.csv")
            df.to_csv(caminho_completo, index=False, encoding='utf-8-sig')
            logger.info(f"Tabela salva: {caminho_completo}")
            
            self.tabelas_extraidas.append({
                'arquivo': nome_arquivo,
                'linhas': len(df),
                'colunas': len(df.columns),
                'caminho': caminho_completo
            })
            
        except Exception as e:
            logger.error(f"Erro ao salvar {nome_arquivo}.csv: {e}")
    
    def extrair_todas_tabelas(self):
        """
        Executa o processo completo de extração das tabelas
        """
        logger.info(f"Iniciando extração do arquivo: {self.caminho_pdf}")
        
        # Detecta tabelas excluídas
        paginas_excluidas = self.detectar_tabelas_excluidas()
        logger.info(f"Encontradas {len(paginas_excluidas)} páginas com tabelas excluídas")
        
        # Obtém número total de páginas
        try:
            with pdfplumber.open(self.caminho_pdf) as pdf:
                total_paginas = len(pdf.pages)
        except Exception as e:
            logger.error(f"Erro ao abrir PDF: {e}")
            return
        
        logger.info(f"Total de páginas no PDF: {total_paginas}")
        
        contador_tabelas = 0
        
        # Processa cada página
        for pagina_num in range(1, total_paginas + 1):
            if pagina_num in paginas_excluidas:
                logger.info(f"Pulando página {pagina_num} (tabela excluída)")
                continue
            
            logger.info(f"Processando página {pagina_num}/{total_paginas}")
            
            # Extrai tabelas da página
            tabelas = self.extrair_tabelas_pagina(pagina_num)
            
            if tabelas:
                titulo_base = self.extrair_titulo_tabela(pagina_num)
                
                for i, tabela in enumerate(tabelas):
                    contador_tabelas += 1
                    
                    if len(tabelas) > 1:
                        nome_arquivo = f"{contador_tabelas:02d}_{titulo_base}_parte_{i+1}"
                    else:
                        nome_arquivo = f"{contador_tabelas:02d}_{titulo_base}"
                    
                    self.salvar_csv(tabela, nome_arquivo)
            else:
                logger.warning(f"Nenhuma tabela encontrada na página {pagina_num}")
        
        # Relatório final
        self.gerar_relatorio_final()
    
    def gerar_relatorio_final(self):
        """
        Gera relatório final da extração
        """
        logger.info("\n" + "="*60)
        logger.info("RELATÓRIO FINAL DA EXTRAÇÃO")
        logger.info("="*60)
        
        logger.info(f"Tabelas excluídas encontradas: {len(self.tabelas_excluidas)}")
        for tabela in self.tabelas_excluidas:
            logger.info(f"  - Página {tabela['pagina']}: {tabela['titulo'][:80]}...")
        
        logger.info(f"\nTabelas extraídas: {len(self.tabelas_extraidas)}")
        for tabela in self.tabelas_extraidas:
            logger.info(f"  - {tabela['arquivo']}.csv ({tabela['linhas']} linhas, {tabela['colunas']} colunas)")
        
        logger.info(f"\nArquivos CSV salvos em: {os.path.abspath(self.pasta_saida)}")
        
        # Salva relatório em arquivo
        try:
            caminho_relatorio = os.path.join(self.pasta_saida, "relatorio_extracao.txt")
            with open(caminho_relatorio, 'w', encoding='utf-8') as f:
                f.write("RELATÓRIO DE EXTRAÇÃO DE TABELAS\n")
                f.write("="*50 + "\n\n")
                f.write(f"Arquivo PDF processado: {self.caminho_pdf}\n")
                f.write(f"Data da extração: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
                
                f.write(f"TABELAS EXCLUÍDAS ({len(self.tabelas_excluidas)}):\n")
                for tabela in self.tabelas_excluidas:
                    f.write(f"  - Página {tabela['pagina']}: {tabela['titulo']}\n")
                
                f.write(f"\nTABELAS EXTRAÍDAS ({len(self.tabelas_extraidas)}):\n")
                for tabela in self.tabelas_extraidas:
                    f.write(f"  - {tabela['arquivo']}.csv ({tabela['linhas']} linhas, {tabela['colunas']} colunas)\n")
            
            logger.info(f"Relatório salvo em: {caminho_relatorio}")
            
        except Exception as e:
            logger.error(f"Erro ao salvar relatório: {e}")

def main():
    """
    Função principal
    """
    # Configurações
    arquivo_pdf = "TabelasInternasRemessaTCEPE2025 - v1.0 - TabelasInternas.pdf"
    pasta_saida = "tabelas_csv"
    
    # Verifica se o arquivo PDF existe
    if not os.path.exists(arquivo_pdf):
        print(f"ERRO: Arquivo PDF não encontrado: {arquivo_pdf}")
        print("Certifique-se de que o arquivo está na mesma pasta do script.")
        return
    
    # Cria e executa o extrator
    extrator = ExtratorTabelasPDF(arquivo_pdf, pasta_saida)
    
    try:
        extrator.extrair_todas_tabelas()
        print(f"\n✅ Extração concluída! Verifique a pasta '{pasta_saida}' para os arquivos CSV.")
        
    except Exception as e:
        logger.error(f"Erro durante a extração: {e}")
        print(f"\n❌ Erro durante a extração: {e}")

if __name__ == "__main__":
    main()
