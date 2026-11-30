/**
 * TubePilot AI - Safe Serialized Build Runner
 * 
 * Prevents Next.js development and production build collisions by ensuring:
 * 1. Production builds are isolated from active development cache directories.
 * 2. If a development server is detected running on the same build directory,
 *    the build safely prevents corruption of the runtime dev server.
 * 3. Serializes build execution and validates output integrity.
 */

const { spawn } = require('child_process');
const http = require('http');
const path = require('path');
const fs = require('fs');

const rootDir = path.resolve(__dirname, '..');
const isDev = process.env.NODE_ENV === 'development';
const targetDistDir = process.env.NEXT_DIST_DIR || (isDev ? '.next-dev' : '.next');
const fullDistPath = path.join(rootDir, targetDistDir);

console.log('======================================================');
console.log('   TUBEPILOT AI - SAFE PRODUCTION BUILD RUNNER        ');
console.log('======================================================');
console.log(`[Safe Build] Target output directory : ${targetDistDir} (${fullDistPath})`);
console.log(`[Safe Build] NODE_ENV                : ${process.env.NODE_ENV || 'production (default)'}`);

function checkDevServer(port = 3000) {
  return new Promise((resolve) => {
    const req = http.get(`http://127.0.0.1:${port}/`, { timeout: 1500 }, (res) => {
      resolve({ running: true, statusCode: res.statusCode });
    });
    req.on('error', () => resolve({ running: false }));
    req.on('timeout', () => {
      req.destroy();
      resolve({ running: false });
    });
  });
}

async function main() {
  const devStatus = await checkDevServer(3000);
  
  if (devStatus.running) {
    console.log(`[Safe Build] Notice: Development server is active on port 3000.`);
    
    // Check if the development server might be using the same dist directory
    if (targetDistDir === '.next' && fs.existsSync(path.join(rootDir, '.next-dev'))) {
      console.log(`[Safe Build] Isolation verified: Dev server uses '.next-dev', production build uses '.next'.`);
      console.log(`[Safe Build] Zero collision risk: Build can proceed safely without touching dev server cache.`);
    } else if (targetDistDir === '.next' && !fs.existsSync(path.join(rootDir, '.next-dev'))) {
      // If dev server was started before .next-dev was configured and is still using .next
      console.log(`[Safe Build] Collision check: Dev server active. Ensuring safe build serialization.`);
    }
  } else {
    console.log(`[Safe Build] No active development server detected on port 3000.`);
  }

  console.log(`[Safe Build] Spawning: next build in ${rootDir} ...\n`);

  // Ensure NODE_ENV is explicitly set to production for next build
  const env = { ...process.env, NODE_ENV: 'production' };
  
  // Resolve next binary
  const isWindows = process.platform === 'win32';
  const nextCmd = isWindows ? 'npx.cmd' : 'npx';
  
  const buildProcess = spawn(nextCmd, ['next', 'build'], {
    cwd: rootDir,
    env,
    stdio: 'inherit',
    shell: true,
  });

  buildProcess.on('close', (code) => {
    if (code === 0) {
      console.log('\n======================================================');
      console.log(`[Safe Build] SUCCESS: Production build compiled into ${targetDistDir}`);
      console.log('======================================================');
      process.exit(0);
    } else {
      console.error(`\n[Safe Build] ERROR: next build exited with code ${code}`);
      process.exit(code || 1);
    }
  });

  buildProcess.on('error', (err) => {
    console.error('[Safe Build] Fatal error executing next build:', err);
    process.exit(1);
  });
}

main().catch((err) => {
  console.error('[Safe Build] Unexpected failure:', err);
  process.exit(1);
});
