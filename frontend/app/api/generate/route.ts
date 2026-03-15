import { promises as fs } from "node:fs";
import path from "node:path";
import { spawn } from "node:child_process";
import { NextRequest, NextResponse } from "next/server";

type GenerateBody = {
  youtubeQuery?: string;
  twitterQuery?: string;
  subreddit?: string;
  youtubeLimit?: number;
  redditLimit?: number;
  twitterLimit?: number;
  newsLimit?: number;
  model?: string;
};

const rootDir = path.resolve(process.cwd(), "..");
const mainPyPath = path.join(rootDir, "main.py");
const outputPath = path.join(rootDir, "data", "viral_ideas_output.json");

function createRunId(): string {
  return `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`;
}

function writeChunkedLogs(prefix: string, chunk: Buffer | string, carry: { value: string }) {
  const text = carry.value + String(chunk);
  const lines = text.split(/\r?\n/);
  carry.value = lines.pop() || "";

  for (const line of lines) {
    const trimmed = line.trim();
    if (trimmed) {
      console.log(`${prefix} ${trimmed}`);
    }
  }
}

function quoteArg(value: string): string {
  const escaped = value.replace(/"/g, '\\"');
  return `"${escaped}"`;
}

function runPython(body: GenerateBody, runId: string): Promise<void> {
  return new Promise((resolve, reject) => {
    const condaEnv = process.env.CONDA_ENV_NAME || "base";
    const forceCondaBase = (process.env.FORCE_CONDA_BASE || "true").toLowerCase() === "true";
    const startedAt = Date.now();

    const pythonArgs = [
      mainPyPath,
      "--youtube-query",
      body.youtubeQuery || "crypto news",
      "--twitter-query",
      body.twitterQuery || "(crypto OR bitcoin OR ethereum) lang:en",
      "--reddit-subreddit",
      body.subreddit || "CryptoCurrency",
      "--youtube-limit",
      String(body.youtubeLimit || 30),
      "--reddit-limit",
      String(body.redditLimit || 40),
      "--twitter-limit",
      String(body.twitterLimit || 60),
      "--news-limit",
      String(body.newsLimit || 30),
      "--model",
      body.model || "llama3.2"
    ];

    const cmd = forceCondaBase ? "conda" : process.env.PYTHON_CMD || "python";
    const args = forceCondaBase ? ["run", "-n", condaEnv, "python", ...pythonArgs] : pythonArgs;

    const command = [cmd, ...args.map(quoteArg)].join(" ");
    console.log(`[generate:${runId}] Launching pipeline`);
    console.log(`[generate:${runId}] Command: ${command}`);

    const child = spawn(command, [], {
      cwd: rootDir,
      shell: true,
      env: process.env
    });

    let stderr = "";
    const stdoutCarry = { value: "" };
    const stderrCarry = { value: "" };

    child.stdout.on("data", (chunk: Buffer | string) => {
      writeChunkedLogs(`[generate:${runId}][python:stdout]`, chunk, stdoutCarry);
    });

    child.stderr.on("data", (chunk: Buffer | string) => {
      stderr += String(chunk);
      writeChunkedLogs(`[generate:${runId}][python:stderr]`, chunk, stderrCarry);
    });

    child.on("error", (error: Error) => {
      reject(error);
    });

    child.on("close", (code: number | null) => {
      if (stdoutCarry.value.trim()) {
        console.log(`[generate:${runId}][python:stdout] ${stdoutCarry.value.trim()}`);
      }
      if (stderrCarry.value.trim()) {
        console.log(`[generate:${runId}][python:stderr] ${stderrCarry.value.trim()}`);
      }

      const durationMs = Date.now() - startedAt;
      if (code === 0) {
        console.log(`[generate:${runId}] Pipeline finished in ${durationMs}ms`);
        resolve();
      } else {
        console.error(`[generate:${runId}] Pipeline failed in ${durationMs}ms with exit code ${code}`);
        reject(new Error(stderr || `Pipeline failed with code ${code}`));
      }
    });
  });
}

export async function POST(req: NextRequest) {
  const runId = createRunId();

  try {
    const body = (await req.json()) as GenerateBody;
    console.log(`[generate:${runId}] Request received`, {
      youtubeQuery: body.youtubeQuery || "crypto news",
      twitterQuery: body.twitterQuery || "(crypto OR bitcoin OR ethereum) lang:en",
      subreddit: body.subreddit || "CryptoCurrency",
      youtubeLimit: body.youtubeLimit || 30,
      redditLimit: body.redditLimit || 40,
      twitterLimit: body.twitterLimit || 60,
      newsLimit: body.newsLimit || 30,
      model: body.model || "llama3.2"
    });

    await runPython(body, runId);

    const outputRaw = await fs.readFile(outputPath, "utf-8");
    const output = JSON.parse(outputRaw);
    console.log(`[generate:${runId}] Response ready`, {
      totalItems: output.total_items,
      retainedItems: output.insights?.engagement_filtering?.retained_items,
      ideas: Array.isArray(output.ideas) ? output.ideas.length : 0
    });

    return NextResponse.json(output, { status: 200 });
  } catch (error) {
    console.error(`[generate:${runId}] Request failed`, error);
    return NextResponse.json(
      {
        error: "Generation failed",
        details: error instanceof Error ? error.message : "Unknown error"
      },
      { status: 500 }
    );
  }
}
