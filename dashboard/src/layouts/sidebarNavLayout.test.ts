import { describe, expect, it } from "vitest";
import type { OctopUser } from "../api/modules/auth";
import { buildNavSections } from "./sidebarNav";
import {
  createGroup,
  deleteGroup,
  editorFromCatalog,
  layoutFromEditor,
  placeItem,
  sectionsFromLayout,
  visibleEditorGroups,
} from "./sidebarNavLayout";

const adminUser = {
  id: 1,
  username: "admin",
  role: "admin",
  permissions: ["*"],
} as OctopUser;

const limitedUser = {
  id: 2,
  username: "ada",
  role: "user",
  permissions: [],
} as OctopUser;

function catalog() {
  return buildNavSections(adminUser, {
    mobileEnabled: true,
    knowledgeBasesEnabled: true,
  });
}

describe("sidebarNavLayout", () => {
  it("keeps the default catalog when no layout is saved", () => {
    const sections = catalog();
    expect(sectionsFromLayout(sections, null)).toBe(sections);
    const editor = editorFromCatalog(sections, null);
    expect(editor.ungrouped).toEqual([
      "chat",
      "experts",
      "tasks",
      "token-usage",
    ]);
    expect(editor.groups.map((group) => group.id)).toEqual([
      "settings",
      "control",
      "admin",
    ]);
    expect(editor.hidden).toEqual([]);
  });

  it("omits empty groups and hidden items from the sidebar", () => {
    const sections = catalog();
    const applied = sectionsFromLayout(sections, {
      groups: [
        { id: "settings", name: "配置" },
        { id: "control" },
        { id: "c_emptygrp1", name: "空组" },
      ],
      items: [
        { key: "chat" },
        { key: "personalization", group: "settings" },
        { key: "token-usage", hidden: true },
        { key: "workbench", group: "control" },
      ],
    });
    expect(applied.map((section) => section.id ?? "front")).toEqual([
      "front",
      "settings",
      "control",
    ]);
    expect(applied[0]?.items.map((item) => item.key)).toEqual(["chat"]);
    expect(applied[1]?.title).toBe("配置");
    expect(applied[1]?.items.map((item) => item.key)).toEqual([
      "personalization",
      "knowledge-bases",
    ]);
    expect(applied[2]?.groupKey).toBe("nav.control");
  });

  it("sends keys missing from a saved layout to hidden", () => {
    const editor = editorFromCatalog(catalog(), {
      groups: [{ id: "settings" }],
      items: [{ key: "chat" }],
    });
    expect(editor.ungrouped).toEqual(["chat"]);
    expect(editor.hidden).toContain("experts");
    expect(editor.hidden).toContain("personalization");
    expect(
      sectionsFromLayout(catalog(), {
        groups: [{ id: "settings" }],
        items: [{ key: "chat" }],
      })
        .flatMap((section) => section.items.map((item) => item.key))
        .includes("experts"),
    ).toBe(false);
  });

  it("moves a deleted group's items to the front of the ungrouped list", () => {
    const editor = editorFromCatalog(catalog(), null);
    const next = deleteGroup(editor, "settings");
    expect(next.groups.map((group) => group.id)).toEqual(["control", "admin"]);
    expect(next.ungrouped.slice(0, 2)).toEqual(["personalization", "channels"]);
    expect(next.ungrouped).toContain("chat");
  });

  it("places an item before another and can hide it", () => {
    const editor = editorFromCatalog(catalog(), null);
    const moved = placeItem(editor, "tasks", { kind: "ungrouped" }, "chat");
    expect(moved.ungrouped.slice(0, 2)).toEqual(["tasks", "chat"]);
    const hidden = placeItem(moved, "tasks", { kind: "hidden" }, null);
    expect(hidden.ungrouped).not.toContain("tasks");
    expect(hidden.hidden).toContain("tasks");
    const layout = layoutFromEditor(hidden);
    expect(layout.items.find((item) => item.key === "tasks")?.hidden).toBe(
      true,
    );
  });

  it("omits nav items and built-in groups the user cannot access", () => {
    const sections = buildNavSections(limitedUser, { mobileEnabled: false });
    const editor = editorFromCatalog(sections, {
      groups: [
        { id: "settings" },
        { id: "admin" },
        { id: "c_aabbccdd", name: "常用" },
      ],
      items: [
        { key: "chat" },
        { key: "admin-users", group: "admin" },
        { key: "channels", group: "settings" },
        { key: "personalization", group: "settings" },
        { key: "tokens", group: "settings" },
      ],
    });
    const shown = [
      ...editor.ungrouped,
      ...Object.values(editor.itemsByGroup).flat(),
      ...editor.hidden,
    ];
    expect(shown).not.toContain("admin-users");
    expect(shown).not.toContain("channels");
    expect(shown).toContain("chat");
    expect(shown).not.toContain("personalization");
    expect(shown).not.toContain("tokens");
    expect(
      visibleEditorGroups(editor, sections).map((group) => group.id),
    ).toEqual(["c_aabbccdd"]);
  });

  it("restores knowledge-bases to the default settings slot when a layout omitted it", () => {
    const sections = catalog();
    const layout = {
      groups: [{ id: "settings" }],
      items: [{ key: "chat" }, { key: "personalization", group: "settings" }],
    };
    const editor = editorFromCatalog(sections, layout);
    expect(editor.hidden).not.toContain("knowledge-bases");
    expect(editor.itemsByGroup.settings).toContain("knowledge-bases");
    const keys = sectionsFromLayout(sections, layout).flatMap((section) =>
      section.items.map((item) => item.key),
    );
    expect(keys).toContain("knowledge-bases");
  });

  it("keeps an explicitly hidden knowledge-bases item hidden", () => {
    const editor = editorFromCatalog(catalog(), {
      groups: [{ id: "settings" }],
      items: [{ key: "knowledge-bases", hidden: true }],
    });
    expect(editor.hidden).toContain("knowledge-bases");
    expect(editor.itemsByGroup.settings ?? []).not.toContain("knowledge-bases");
  });

  it("cannot revive knowledge-bases from a saved layout when the entry is off", () => {
    const sections = buildNavSections(adminUser, {
      mobileEnabled: true,
      knowledgeBasesEnabled: false,
    });
    const applied = sectionsFromLayout(sections, {
      groups: [{ id: "settings" }],
      items: [
        { key: "chat" },
        { key: "knowledge-bases", group: "settings" },
        { key: "personalization", group: "settings" },
      ],
    });
    const keys = applied.flatMap((section) =>
      section.items.map((item) => item.key),
    );
    expect(keys).not.toContain("knowledge-bases");
    const editor = editorFromCatalog(sections, {
      groups: [{ id: "settings" }],
      items: [{ key: "knowledge-bases", group: "settings" }],
    });
    expect(editor.ungrouped).not.toContain("knowledge-bases");
    expect(Object.values(editor.itemsByGroup).flat()).not.toContain(
      "knowledge-bases",
    );
    expect(editor.hidden).not.toContain("knowledge-bases");
  });

  it("keeps a new empty group only in the editor", () => {
    const editor = createGroup(
      editorFromCatalog(catalog(), null),
      "c_aabbccdd",
      "常用",
    );
    expect(editor.groups.at(-1)?.name).toBe("常用");
    const applied = sectionsFromLayout(catalog(), layoutFromEditor(editor));
    expect(applied.some((section) => section.id === "c_aabbccdd")).toBe(false);
  });
});
