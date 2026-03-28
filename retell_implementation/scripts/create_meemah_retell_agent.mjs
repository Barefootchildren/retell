import fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const ROOT = path.resolve(__dirname, '..');
const KB_PATH = path.join(ROOT, 'kb', 'meemah_retell_kb.md');
const BLUEPRINT_PATH = path.join(ROOT, 'config', 'meemah_flow_blueprint.json');
const BOOSTED_KEYWORDS_PATH = path.join(ROOT, 'config', 'meemah_boosted_keywords.json');
const OUTPUT_DIR = path.join(ROOT, 'output');
const API_BASE_URL = process.env.RETELL_BASE_URL || 'https://api.retellai.com';
const DEFAULT_WEBHOOK_EVENTS = ['call_started', 'transcript_updated', 'call_ended', 'call_analyzed'];
const ALLOWED_WEBHOOK_EVENTS = new Set([
  'call_started',
  'call_ended',
  'call_analyzed',
  'transcript_updated',
  'transfer_started',
  'transfer_bridged',
  'transfer_cancelled',
  'transfer_ended',
]);

function parseArgs(argv) {
  const args = {
    dryRun: false,
    agentName: process.env.RETELL_AGENT_NAME || 'MEEMAH Front Desk Agent',
    apiKey: process.env.RETELL_API_KEY || '',
    voiceId: process.env.RETELL_VOICE_ID || '',
    transferNumber: process.env.RETELL_TRANSFER_NUMBER || '',
    toolsBaseUrl: process.env.RETELL_TOOLS_BASE_URL || '',
    sttMode: process.env.RETELL_STT_MODE || 'accurate',
    sttProvider: process.env.RETELL_STT_PROVIDER || '',
    sttEndpointingMs: process.env.RETELL_STT_ENDPOINTING_MS || '',
    denoisingMode: process.env.RETELL_DENOISING_MODE || '',
    vocabSpecialization: process.env.RETELL_VOCAB_SPECIALIZATION || '',
    webhookUrl: process.env.RETELL_WEBHOOK_URL || '',
    webhookEvents: process.env.RETELL_WEBHOOK_EVENTS || '',
    webhookTimeoutMs: process.env.RETELL_WEBHOOK_TIMEOUT_MS || '',
    boostedKeywordsFile: process.env.RETELL_BOOSTED_KEYWORDS_FILE || BOOSTED_KEYWORDS_PATH,
  };

  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === '--dry-run') {
      args.dryRun = true;
      continue;
    }
    if (arg.startsWith('--agent-name=')) {
      args.agentName = arg.split('=', 2)[1];
      continue;
    }
    if (arg.startsWith('--api-key=')) {
      args.apiKey = arg.split('=', 2)[1];
      continue;
    }
    if (arg.startsWith('--voice-id=')) {
      args.voiceId = arg.split('=', 2)[1];
      continue;
    }
    if (arg.startsWith('--transfer-number=')) {
      args.transferNumber = arg.split('=', 2)[1];
      continue;
    }
    if (arg.startsWith('--tools-base-url=')) {
      args.toolsBaseUrl = arg.split('=', 2)[1];
      continue;
    }
    if (arg.startsWith('--stt-mode=')) {
      args.sttMode = arg.split('=', 2)[1];
      continue;
    }
    if (arg.startsWith('--stt-provider=')) {
      args.sttProvider = arg.split('=', 2)[1];
      continue;
    }
    if (arg.startsWith('--stt-endpointing-ms=')) {
      args.sttEndpointingMs = arg.split('=', 2)[1];
      continue;
    }
    if (arg.startsWith('--denoising-mode=')) {
      args.denoisingMode = arg.split('=', 2)[1];
      continue;
    }
    if (arg.startsWith('--vocab-specialization=')) {
      args.vocabSpecialization = arg.split('=', 2)[1];
      continue;
    }
    if (arg.startsWith('--webhook-url=')) {
      args.webhookUrl = arg.split('=', 2)[1];
      continue;
    }
    if (arg.startsWith('--webhook-events=')) {
      args.webhookEvents = arg.split('=', 2)[1];
      continue;
    }
    if (arg.startsWith('--webhook-timeout-ms=')) {
      args.webhookTimeoutMs = arg.split('=', 2)[1];
      continue;
    }
    if (arg.startsWith('--boosted-keywords-file=')) {
      args.boostedKeywordsFile = arg.split('=', 2)[1];
    }
  }

  return args;
}

function requireValue(value, label) {
  if (!value) {
    throw new Error(`Missing required value: ${label}`);
  }
}

function isLocalhostUrl(url) {
  try {
    const parsed = new URL(url);
    return ['localhost', '127.0.0.1', '0.0.0.0'].includes(parsed.hostname);
  } catch {
    return false;
  }
}

function deepClone(value) {
  return JSON.parse(JSON.stringify(value));
}

function replacePlaceholders(value, replacements) {
  if (typeof value === 'string') {
    return Object.entries(replacements).reduce(
      (current, [key, replacement]) => current.split(key).join(replacement),
      value,
    );
  }
  if (Array.isArray(value)) {
    return value.map((entry) => replacePlaceholders(entry, replacements));
  }
  if (value && typeof value === 'object') {
    return Object.fromEntries(
      Object.entries(value).map(([key, entry]) => [key, replacePlaceholders(entry, replacements)]),
    );
  }
  return value;
}

function removeNullish(value) {
  if (Array.isArray(value)) {
    return value
      .map((entry) => removeNullish(entry))
      .filter((entry) => entry !== undefined);
  }
  if (value && typeof value === 'object') {
    return Object.fromEntries(
      Object.entries(value)
        .map(([key, entry]) => [key, removeNullish(entry)])
        .filter(([, entry]) => entry !== undefined),
    );
  }
  if (value === null || value === undefined) {
    return undefined;
  }
  return value;
}

function parseOptionalEnum(value, allowedValues, label) {
  if (!value) {
    return undefined;
  }
  if (!allowedValues.includes(value)) {
    throw new Error(`Invalid ${label}: "${value}". Allowed values: ${allowedValues.join(', ')}`);
  }
  return value;
}

function parseOptionalInteger(value, label) {
  if (!value) {
    return undefined;
  }

  const parsed = Number.parseInt(value, 10);
  if (!Number.isInteger(parsed)) {
    throw new Error(`Invalid ${label}: "${value}"`);
  }
  return parsed;
}

function normalizeStringList(values) {
  return values
    .map((value) => String(value).trim())
    .filter(Boolean);
}

function parseWebhookEvents(value) {
  if (!value) {
    return [];
  }

  const events = normalizeStringList(String(value).split(','));
  for (const event of events) {
    if (!ALLOWED_WEBHOOK_EVENTS.has(event)) {
      throw new Error(
        `Invalid RETELL_WEBHOOK_EVENTS or --webhook-events value: "${event}". Allowed values: ${Array.from(ALLOWED_WEBHOOK_EVENTS).join(', ')}`,
      );
    }
  }
  return events;
}

async function loadOptionalStringList(filePath) {
  if (!filePath) {
    return [];
  }

  try {
    const raw = await fs.readFile(filePath, 'utf8');
    if (path.extname(filePath).toLowerCase() === '.json') {
      const parsed = JSON.parse(raw);
      if (!Array.isArray(parsed)) {
        throw new Error(`Expected an array in ${filePath}`);
      }
      return normalizeStringList(parsed);
    }

    return normalizeStringList(raw.split(/\r?\n/));
  } catch (error) {
    if (error && typeof error === 'object' && error.code === 'ENOENT') {
      return [];
    }
    throw error;
  }
}

function buildPromptEdge(edge) {
  return {
    id: edge.id,
    transition_condition: {
      type: 'prompt',
      prompt: edge.prompt,
    },
    destination_node_id: edge.destination,
  };
}

function buildGlobalNodeSetting(setting) {
  if (!setting) {
    return undefined;
  }

  const built = {
    condition: setting.condition,
    cool_down: setting.cool_down,
    go_back_conditions: (setting.go_back_conditions || []).map((edge) => ({
      id: edge.id,
      transition_condition: {
        type: 'prompt',
        prompt: edge.prompt,
      },
      destination_node_id: edge.destination,
    })),
  };

  return removeNullish(built);
}

function buildConversationNode(node, blueprint, kbId, replacements) {
  const sharedTools = blueprint.shared_tools || {};
  const tools = (node.tool_names || []).map((toolName) => {
    const tool = sharedTools[toolName];
    if (!tool) {
      throw new Error(`Unknown shared tool referenced by node "${node.id}": ${toolName}`);
    }
    return replacePlaceholders(deepClone(tool), replacements);
  });

  return removeNullish({
    id: node.id,
    type: 'conversation',
    name: node.name,
    instruction: {
      type: 'prompt',
      text: node.instruction,
    },
    edges: (node.edges || []).map(buildPromptEdge),
    global_node_setting: buildGlobalNodeSetting(node.global_node_setting),
    knowledge_base_ids: node.use_kb ? [kbId] : undefined,
    tools,
  });
}

function buildEndNode(node) {
  return removeNullish({
    id: node.id,
    type: 'end',
    name: node.name,
    instruction: {
      type: 'static_text',
      text: node.instruction,
    },
    speak_during_execution: node.speak_during_execution ?? true,
  });
}

function buildFlowPayload(blueprint, kbId, transferNumber, toolsBaseUrl) {
  const replacements = {
    '__KB_ID__': kbId,
    '__TRANSFER_NUMBER__': transferNumber,
    '__TOOLS_BASE_URL__': toolsBaseUrl.replace(/\/+$/, ''),
  };

  const nodes = (blueprint.nodes || []).map((node) => {
    if (node.type === 'conversation') {
      return buildConversationNode(node, blueprint, kbId, replacements);
    }
    if (node.type === 'end') {
      return buildEndNode(node);
    }
    throw new Error(`Unsupported blueprint node type: ${node.type}`);
  });

  return removeNullish({
    model_choice: blueprint.model_choice,
    model_temperature: blueprint.model_temperature,
    start_speaker: blueprint.start_speaker,
    start_node_id: blueprint.start_node_id,
    tool_call_strict_mode: blueprint.tool_call_strict_mode,
    default_dynamic_variables: blueprint.default_dynamic_variables,
    global_prompt: blueprint.global_prompt,
    knowledge_base_ids: [kbId],
    kb_config: blueprint.kb_config,
    nodes,
  });
}

function buildAgentPayload(flowId, voiceId, agentName, agentSettings) {
  const webhookEvents = agentSettings.webhookEvents.length ? agentSettings.webhookEvents : undefined;
  return removeNullish({
    agent_name: agentName,
    voice_id: voiceId,
    language: 'en-US',
    allow_user_dtmf: true,
    normalize_for_speech: true,
    ring_duration_ms: 20000,
    stt_mode: agentSettings.sttMode,
    custom_stt_config: agentSettings.customSttConfig,
    denoising_mode: agentSettings.denoisingMode,
    vocab_specialization: agentSettings.vocabSpecialization,
    boosted_keywords: agentSettings.boostedKeywords.length ? agentSettings.boostedKeywords : undefined,
    webhook_url: agentSettings.webhookUrl || undefined,
    webhook_events: webhookEvents,
    webhook_timeout_ms: agentSettings.webhookTimeoutMs,
    response_engine: {
      type: 'conversation-flow',
      conversation_flow_id: flowId,
    },
  });
}

function buildKbPreviewPayload(kbText) {
  return {
    knowledge_base_name: 'MEEMAH KB',
    knowledge_base_texts: [
      {
        title: 'MEEMAH Retell KB',
        text: kbText,
      },
    ],
    max_chunk_size: 2000,
    min_chunk_size: 400,
  };
}

function buildKbFormData(kbText) {
  const form = new FormData();
  form.append('knowledge_base_name', 'MEEMAH KB');
  form.append(
    'knowledge_base_texts',
    JSON.stringify([
      {
        title: 'MEEMAH Retell KB',
        text: kbText,
      },
    ]),
  );
  form.append('max_chunk_size', '2000');
  form.append('min_chunk_size', '400');
  return form;
}

async function ensureOutputDir() {
  await fs.mkdir(OUTPUT_DIR, { recursive: true });
}

async function writeJson(fileName, value) {
  await fs.writeFile(path.join(OUTPUT_DIR, fileName), `${JSON.stringify(value, null, 2)}\n`, 'utf8');
}

async function writeText(fileName, value) {
  await fs.writeFile(path.join(OUTPUT_DIR, fileName), value, 'utf8');
}

async function apiPostJson(endpoint, payload, apiKey) {
  const response = await fetch(`${API_BASE_URL}${endpoint}`, {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${apiKey}`,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(payload),
  });
  return handleApiResponse(response);
}

async function apiPostForm(endpoint, formData, apiKey) {
  const response = await fetch(`${API_BASE_URL}${endpoint}`, {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${apiKey}`,
    },
    body: formData,
  });
  return handleApiResponse(response);
}

async function handleApiResponse(response) {
  const rawText = await response.text();
  let body;
  try {
    body = rawText ? JSON.parse(rawText) : {};
  } catch {
    body = { raw: rawText };
  }

  if (!response.ok) {
    throw new Error(`Retell API ${response.status}: ${JSON.stringify(body, null, 2)}`);
  }

  return body;
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  requireValue(args.voiceId, 'RETELL_VOICE_ID or --voice-id');
  requireValue(args.transferNumber, 'RETELL_TRANSFER_NUMBER or --transfer-number');
  requireValue(args.toolsBaseUrl, 'RETELL_TOOLS_BASE_URL or --tools-base-url');

  if (!args.dryRun) {
    requireValue(args.apiKey, 'RETELL_API_KEY or --api-key');
  }

  if (isLocalhostUrl(args.toolsBaseUrl)) {
    console.warn('Warning: the tool base URL points to localhost. Retell cloud will not be able to call it from production.');
  }

  const kbText = await fs.readFile(KB_PATH, 'utf8');
  const blueprint = JSON.parse(await fs.readFile(BLUEPRINT_PATH, 'utf8'));
  const boostedKeywords = await loadOptionalStringList(args.boostedKeywordsFile);
  const webhookEvents = parseWebhookEvents(args.webhookEvents);
  const webhookTimeoutMs = parseOptionalInteger(
    args.webhookTimeoutMs,
    'RETELL_WEBHOOK_TIMEOUT_MS or --webhook-timeout-ms',
  );
  const sttMode = parseOptionalEnum(args.sttMode, ['fast', 'accurate', 'custom'], 'RETELL_STT_MODE or --stt-mode') || 'accurate';
  const denoisingMode = parseOptionalEnum(
    args.denoisingMode,
    ['no-denoise', 'noise-cancellation', 'noise-and-background-speech-cancellation'],
    'RETELL_DENOISING_MODE or --denoising-mode',
  );
  const vocabSpecialization = parseOptionalEnum(
    args.vocabSpecialization,
    ['general', 'medical'],
    'RETELL_VOCAB_SPECIALIZATION or --vocab-specialization',
  );

  let customSttConfig;
  if (sttMode === 'custom') {
    const sttProvider = parseOptionalEnum(
      args.sttProvider,
      ['azure', 'deepgram'],
      'RETELL_STT_PROVIDER or --stt-provider',
    );
    const sttEndpointingMs = parseOptionalInteger(
      args.sttEndpointingMs,
      'RETELL_STT_ENDPOINTING_MS or --stt-endpointing-ms',
    );
    requireValue(sttProvider, 'RETELL_STT_PROVIDER or --stt-provider');
    requireValue(sttEndpointingMs, 'RETELL_STT_ENDPOINTING_MS or --stt-endpointing-ms');
    customSttConfig = {
      provider: sttProvider,
      endpointing_ms: sttEndpointingMs,
    };
  }

  const agentSettings = {
    sttMode,
    customSttConfig,
    denoisingMode,
    vocabSpecialization,
    boostedKeywords,
    webhookUrl: args.webhookUrl,
    webhookEvents: args.webhookUrl ? (webhookEvents.length ? webhookEvents : DEFAULT_WEBHOOK_EVENTS) : [],
    webhookTimeoutMs: args.webhookUrl ? (webhookTimeoutMs ?? 10000) : undefined,
  };

  await ensureOutputDir();
  await writeText('kb_source_preview.md', kbText);

  const kbPreviewPayload = buildKbPreviewPayload(kbText);
  const dryRunKbId = 'kb_placeholder_meemah';
  const flowPayload = buildFlowPayload(blueprint, dryRunKbId, args.transferNumber, args.toolsBaseUrl);
  const dryRunFlowId = 'flow_placeholder_meemah';
  const agentPayload = buildAgentPayload(dryRunFlowId, args.voiceId, args.agentName, agentSettings);

  await writeJson('knowledge_base.request.preview.json', kbPreviewPayload);
  await writeJson('conversation_flow.request.preview.json', flowPayload);
  await writeJson('agent.request.preview.json', agentPayload);

  if (args.dryRun) {
    console.log(`Dry run complete. Preview payloads were written to ${OUTPUT_DIR}`);
    return;
  }

  const kbResponse = await apiPostForm('/create-knowledge-base', buildKbFormData(kbText), args.apiKey);
  const kbId = kbResponse.knowledge_base_id;

  const createdFlowPayload = buildFlowPayload(blueprint, kbId, args.transferNumber, args.toolsBaseUrl);
  const flowResponse = await apiPostJson('/create-conversation-flow', createdFlowPayload, args.apiKey);
  const flowId = flowResponse.conversation_flow_id;

  const createdAgentPayload = buildAgentPayload(flowId, args.voiceId, args.agentName, agentSettings);
  const agentResponse = await apiPostJson('/create-agent', createdAgentPayload, args.apiKey);

  await writeJson('knowledge_base.response.json', kbResponse);
  await writeJson('conversation_flow.request.created.json', createdFlowPayload);
  await writeJson('conversation_flow.response.json', flowResponse);
  await writeJson('agent.request.created.json', createdAgentPayload);
  await writeJson('agent.response.json', agentResponse);
  await writeJson('created_resources.json', {
    knowledge_base_id: kbId,
    conversation_flow_id: flowId,
    agent_id: agentResponse.agent_id,
  });

  console.log('Retell resources created successfully.');
  console.log(`Knowledge Base: ${kbId}`);
  console.log(`Conversation Flow: ${flowId}`);
  console.log(`Agent: ${agentResponse.agent_id}`);
}

main().catch((error) => {
  console.error(error instanceof Error ? error.message : String(error));
  process.exitCode = 1;
});
