#!/usr/bin/env node
// Thin, no-business-logic cross-platform launcher for the literature-research
// MCP stdio server. Node is already a required install dependency (the math
// renderability preflight uses it), so it is a safe bootstrap interpreter.
//
// This launcher ONLY:
//   1. resolves the skill directory
//   2. resolves a Python interpreter (prefer the skill .venv; fall back to a
//      platform-appropriate system Python)
//   3. spawns scripts/mcp_server.py with inherited stdio + env
//   4. forwards the exit code / signals
//
// It contains NO MCP schema, NO research logic, NO credentials, and performs
// NO workspace mutation. The Python mcp_server.py retains its own venv
// re-exec as defense-in-depth; this launcher avoids a circular startup by
// preferring the venv interpreter directly when present.

"use strict";

const { spawn } = require("node:child_process");
const fs = require("node:fs");
const path = require("node:path");

/**
 * Resolve the skill directory.
 *
 * Priority:
 *   1. LITERATURE_RESEARCH_SKILL_DIR env (explicit override)
 *   2. parent of this script's directory (scripts/ -> skill root)
 *
 * @param {string} scriptDir  - __dirname of the launcher
 * @param {object} env        - process env (injectable for tests)
 * @returns {string}
 */
function resolveSkillDir(scriptDir, env) {
  const configured = env.LITERATURE_RESEARCH_SKILL_DIR;
  if (configured) {
    return path.resolve(configured);
  }
  return path.resolve(scriptDir, "..");
}

/**
 * Build the ordered list of candidate Python interpreters for a platform.
 *
 * The venv is always preferred. Fallback order is platform-specific so the
 * launcher does not depend on a `python` alias existing on PATH (Windows
 * users may only have `py`).
 *
 * @param {string} skillDir
 * @param {string} platform    - process.platform (injectable)
 * @param {(p:string)=>boolean} isFile - injectable fs probe (tests)
 * @returns {Array<{cmd:string, args:string[]}>}
 */
function candidateInterpreters(skillDir, platform, isFile) {
  const isWin = platform && platform.startsWith("win");
  const venvPython = isWin
    ? path.join(skillDir, ".venv", "Scripts", "python.exe")
    : path.join(skillDir, ".venv", "bin", "python");
  const candidates = [];
  if (isFile(venvPython)) {
    candidates.push({ cmd: venvPython, args: [] });
  }
  if (isWin) {
    candidates.push({ cmd: "py", args: ["-3"] });
    candidates.push({ cmd: "python", args: [] });
  } else {
    candidates.push({ cmd: "python3", args: [] });
    candidates.push({ cmd: "python", args: [] });
  }
  return candidates;
}

/**
 * Resolve the first usable interpreter (the venv one if present), else null.
 */
function resolvePython(skillDir, platform, isFile) {
  const list = candidateInterpreters(skillDir, platform, isFile);
  return list.length ? list[0] : null;
}

function main() {
  const scriptDir = __dirname;
  const skillDir = resolveSkillDir(scriptDir, process.env);
  const serverScript = path.join(skillDir, "scripts", "mcp_server.py");
  if (!fs.existsSync(serverScript)) {
    process.stderr.write(
      `mcp_launcher: mcp_server.py not found at ${serverScript}\n`,
    );
    process.exit(1);
  }
  const isFile = (p) => {
    try {
      return fs.existsSync(p) && fs.statSync(p).isFile();
    } catch {
      return false;
    }
  };
  const candidates = candidateInterpreters(skillDir, process.platform, isFile);
  const extraArgs = process.argv.slice(2);

  function tryLaunch(idx) {
    if (idx >= candidates.length) {
      process.stderr.write(
        "mcp_launcher: no usable Python interpreter found (tried: " +
          candidates.map((c) => c.cmd).join(", ") +
          ")\n",
      );
      process.exit(1);
    }
    const { cmd, args } = candidates[idx];
    const child = spawn(
      cmd,
      [...args, serverScript, ...extraArgs],
      { stdio: "inherit", env: process.env },
    );
    child.on("error", (err) => {
      if (err.code === "ENOENT") {
        tryLaunch(idx + 1);
        return;
      }
      process.stderr.write(`mcp_launcher: failed to spawn ${cmd}: ${err}\n`);
      process.exit(1);
    });
    child.on("exit", (code, signal) => {
      if (signal) {
        process.kill(process.pid, signal);
      } else {
        process.exit(code ?? 1);
      }
    });
  }
  tryLaunch(0);
}

module.exports = { resolveSkillDir, candidateInterpreters, resolvePython };

if (require.main === module) {
  main();
}
