# GranuPySim

Uma simulação física **“Falling Sand”** desenvolvida em **Python + Pygame + NumPy**, com visual HD, múltiplos materiais interativos, efeitos de fogo e fumaça, e ferramentas avançadas de desenho (linhas, círculos, retângulos e carimbos).

<img width="1437" height="837" alt="image" src="https://github.com/user-attachments/assets/649a0236-51f8-469d-8381-5ec54e9b8b67" />

---

## Principais Recursos

- **Materiais físicos dinâmicos**:
  - **Sand** – areia granular, acumula e desloca líquidos  
  - **Water** – flui, espalha e interage com outros materiais  
  - **Wall** – barreira estática  
  - **Fire** – se propaga por madeira e óleo, gera fumaça  
  - **Smoke** – sobe, se dispersa no ar  
  - **Wood** – combustível sólido que **flutua** na água  
  - **Oil** – combustível líquido inflamável  
  - **Empty** – espaço vazio / apagador  

- **Madeira flutuante com física realista**: sobe na água e desloca o líquido  
- **Fogo com combustão e fumaça** dinâmica  
- **Ferramentas de desenho**:  
  - Linha (`L`), Retângulo (`Q`), Círculo (`W`), e modo Livre (`V`)  
  - **Carimbos (Stamps)**: parede, árvore e casa  
- **Espelhamento (Mirror Paint)** e **Eyedropper (E)**  
- **HUD modernizado** com FPS dinâmico e paleta de materiais  
- **Tela HD (1440×810)** com suavização e performance fluida  
- **Captura de tela automática (F12)**  

---

## Controles

| Categoria | Tecla / Ação | Descrição |
|------------|---------------|------------|
| **Materiais** | `1–6, 0, 9` | Seleciona material ativo |
| | `E` | Conta-gotas (pega o material sob o cursor) |
| **Pintura** | `Mouse Esquerdo` | Pinta o material selecionado |
| | `Mouse Direito` | Apaga (define como EMPTY) |
| | `Scroll ↑/↓` | Ajusta tamanho do pincel |
| **Formas** | `V` | Modo Livre |
| | `L` | Linha |
| | `Q` | Retângulo preenchido |
| | `W` | Círculo preenchido |
| **Extras** | `B` | Alterna pincel circular/quadrado |
| | `M` | Ativa espelhamento |
| | `P` | Pausa simulação |
| | `.` | Avança 1 passo (se pausado) |
| | `[` / `]` | Ajusta passos por frame |
| | `C` | Limpa o mapa |
| | `R` | Restaura o chão |
| | `H` | Alterna lado do HUD |
| | `F11` | Tela cheia |
| | `F12` | Captura de tela |
| **Stamps** | `7` | Barra de parede |
| | `8` | Árvore |
| | `Shift+9` | Casa (telhado de madeira) |
| **Saída** | `ESC` | Encerra o programa |

---

Instale as dependências:
```bash
pip install pygame numpy
```

---

## Como Funciona

O simulador utiliza uma **autômato celular 2D**, onde cada célula representa um material.  
A cada passo de tempo, regras locais são aplicadas para gerar comportamentos emergentes:

- **Areia** cai, empilha e substitui líquidos.  
- **Água e óleo** fluem lateralmente.  
- **Madeira** é menos densa e **flutua** sobre a água.  
- **Fogo** se propaga por óleo e madeira, gerando **fumaça**.  
- **Fumaça** sobe e se dispersa com o tempo.
