#import "@preview/touying:0.8.1": *
#import themes.simple: centered-slide, simple-theme
#import "base_template.typ": *
#import "notes_template.typ": notes

#let cetz-canvas = touying-reduce.with(cetz)
#let slidebreak(weak: true) = { slides-only(pagebreak(weak: weak)) }

#let solutions = {
  let valid-values = ("true": true, "false": false)
  let value = lower(sys.inputs.at("solutions", default: "true"))
  assert(value in valid-values) //, message: "`--input solutions` must be true or false")
  valid-values.at(value)
}

#let remark = remark-block
#let example = touying-reduce.with(example-box.with(outlined: false))
#let proof = touying-reduce.with(proof)
#let (theorem-counter, theorem-box, theorem, show-theorem) = make-frame(
  "theorem",
  theorion-i18n-map.at("theorem"),
  inherited-levels: 2,
  render: render-fn.with(fill: red.darken(20%)),
)
#let (lemma-counter, lemma-box, lemma, show-lemma) = make-frame(
  "lemma",
  theorion-i18n-map.at("lemma"),
  counter: theorem-counter,
  render: render-fn.with(fill: teal.darken(10%)),
)
#let (definition-counter, definition-box, definition, show-definition) = make-frame(
  "definition",
  theorion-i18n-map.at("definition"),
  counter: theorem-counter,
  render: render-fn.with(fill: orange),
)
#let (proposition-counter, proposition-box, proposition, show-proposition) = make-frame(
  "proposition",
  theorion-i18n-map.at("proposition"),
  counter: theorem-counter,
  render: render-fn.with(fill: blue.darken(10%)),
)
#let (property-counter, property-box, property, show-property) = make-frame(
  "property",
  theorion-i18n-map.at("property"),
  counter: theorem-counter,
  render: render-fn.with(fill: eastern.darken(10%)),
)

#let theory(doc) = {
  show: base

  if not solutions {
    set-result("noanswer")
  }
  set document(author: "Thomas Louf", title: "Discrete Mathematics @ UC3M - Lecture notes")

  set heading(numbering: "1.1")
  show heading.where(level: 1): it => {
    counter(math.equation).update(0)
    counter(figure.where(kind: image)).update(0)
    counter(figure.where(kind: table)).update(0)
    counter(figure.where(kind: raw)).update(0)
    align(center)[#it]
  }
  set math.equation(numbering: none)
  set-leading-zero(true)

  show table: set par(leading: 0.5em)
  show: simple-theme.with(
    aspect-ratio: "16-9",
    header: utils.display-current-heading(
      level: 2,
      setting: utils.fit-to-width.with(grow: false, 100%),
    ),
    header-right: context utils.slide-counter.display(),
    footer: none,
    footer-right: none,
    subslide-preamble: context {
      let h = utils.current-heading(level: 3)
      if h != none and utils.slide-counter.at(h.location()).first() == utils.slide-counter.get().first() {
        block(below: 1.5em, text(1.2em, weight: "bold", utils.display-current-heading(level: 3)))
      }
    },
    config-common(
      slide-level: 3,
      frozen-counters: (theorem-counter,),
      article-theme: notes,
      new-subsection-slide-fn: (config: (:), body) => centered-slide(
        config: config,
        text(1.2em, weight: "bold", utils.display-current-heading(level: 2)),
      ),
    ),
  )
  doc
}
