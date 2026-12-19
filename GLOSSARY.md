# Template APM

Domain language for this project. Replace the example term with the project's
own terms. See the `domain-modeling` skill for the format.

## Language

**Skill**:
A reusable folder of agent instructions and optional scripts. Shared skills
are managed dependencies; project-only skills describe local workflows.
_Avoid_: Plugin, prompt pack

**Catalogue record**:
An entry for a particular edition or media format of a work.
_Avoid_: Book, when editions or formats need to be distinguished

**Holding**:
A library branch's copies of a **Catalogue record**, including their
availability and shelf location.
_Avoid_: Search hit

**Available**:
A **Holding** marked "Inne" by the catalogue at the time of checking.
It does not guarantee that a copy will remain on the shelf.
_Avoid_: Reservable
