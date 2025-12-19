/**
 * Seamless Episode Transition Player
 * Handles smooth crossfade transitions between episodes
 */

class SeamlessTransitionPlayer {
    constructor() {
        // Video elements
        this.video1 = document.getElementById('video1');
        this.video2 = document.getElementById('video2');
        
        // UI elements
        this.playBtn = document.getElementById('playBtn');
        this.pauseBtn = document.getElementById('pauseBtn');
        this.testTransitionBtn = document.getElementById('testTransitionBtn');
        this.currentTimeDisplay = document.getElementById('currentTime');
        this.durationDisplay = document.getElementById('duration');
        this.progressBar = document.getElementById('progressBar');
        this.progressFill = document.getElementById('progressFill');
        this.logContainer = document.getElementById('logContainer');
        this.episodeTag = document.getElementById('episodeTag');
        
        // State
        this.isTransitioning = false;
        this.transitionConfig = null;
        this.currentVideo = 1;
        this.hasPreBuffered = false;
        
        // Bind methods
        this.setupEventListeners();
        this.loadTransitionConfig();
    }
    
    setupEventListeners() {
        // Play/Pause buttons
        this.playBtn.addEventListener('click', () => this.play());
        this.pauseBtn.addEventListener('click', () => this.pause());
        this.testTransitionBtn.addEventListener('click', () => this.jumpToTransition());
        
        // Video events
        this.video1.addEventListener('timeupdate', () => this.onTimeUpdate());
        this.video1.addEventListener('loadedmetadata', () => this.onMetadataLoaded());
        this.video1.addEventListener('canplay', () => this.log('Video 1 ready to play'));
        this.video2.addEventListener('canplay', () => this.log('Video 2 ready to play'));
        
        // Progress bar
        this.progressBar.addEventListener('click', (e) => this.seek(e));
        
        // Prevent video2 controls
        this.video2.removeAttribute('controls');
    }
    
    async loadTransitionConfig() {
        try {
            const response = await fetch('transition_config.json');
            this.transitionConfig = await response.json();
            
            this.log('✅ Loaded transition configuration');
            this.updateUI();
            
            // Pre-load video metadata
            this.video1.load();
            this.video2.load();
            
        } catch (error) {
            this.log('⚠️ No transition config found, using defaults', 'warning');
            // Use default config
            this.transitionConfig = {
                video1: {
                    transition_time: 35.0
                },
                video2: {
                    start_time: 2.0
                },
                transition: {
                    type: 'CROSSFADE',
                    duration: 2.0,
                    similarity_score: 0.0
                },
                prebuffer: {
                    start_time: 5.0
                }
            };
            this.updateUI();
        }
    }
    
    updateUI() {
        if (!this.transitionConfig) return;
        
        const config = this.transitionConfig;
        
        // Update info panel
        const transitionType = document.getElementById('transitionType');
        transitionType.textContent = config.transition.type;
        transitionType.className = 'status-badge ' + 
            (config.transition.type === 'SEAMLESS' ? 'status-seamless' : 'status-crossfade');
        
        document.getElementById('v1TransitionTime').textContent = 
            config.video1.transition_time.toFixed(1) + 's';
        document.getElementById('v2StartTime').textContent = 
            config.video2.start_time.toFixed(1) + 's';
        document.getElementById('similarityScore').textContent = 
            config.transition.similarity_score.toFixed(3);
    }
    
    onMetadataLoaded() {
        const duration = this.video1.duration;
        this.durationDisplay.textContent = this.formatTime(duration);
    }
    
    onTimeUpdate() {
        if (this.isTransitioning || this.currentVideo !== 1) return;
        
        const currentTime = this.video1.currentTime;
        const duration = this.video1.duration;
        
        // Update time display
        this.currentTimeDisplay.textContent = this.formatTime(currentTime);
        
        // Update progress bar
        const progress = (currentTime / duration) * 100;
        this.progressFill.style.width = progress + '%';
        
        if (!this.transitionConfig) return;
        
        // Check if we should pre-buffer video 2
        if (!this.hasPreBuffered && 
            currentTime >= this.transitionConfig.prebuffer.start_time) {
            this.preBufferVideo2();
        }
        
        // Check if we should start transition
        if (currentTime >= this.transitionConfig.video1.transition_time - 0.1) {
            this.executeTransition();
        }
    }
    
    preBufferVideo2() {
        this.hasPreBuffered = true;
        this.log('🔄 Pre-buffering Episode 2...');
        this.video2.load();
        
        // Set start position
        this.video2.currentTime = this.transitionConfig.video2.start_time;
    }
    
    async executeTransition() {
        if (this.isTransitioning) return;
        
        this.isTransitioning = true;
        const transitionType = this.transitionConfig.transition.type;
        const duration = this.transitionConfig.transition.duration;
        
        this.log(`🎬 Starting transition - ${transitionType} (${duration}s)`);
        
        try {
            if (transitionType === 'SEAMLESS' || transitionType === 'CROSSFADE') {
                // Crossfade transition
                await this.executeCrossfade(duration);
            } else if (transitionType === 'FADE_IN_FROM_BLACK') {
                // Fade in from black transition
                await this.executeFadeInFromBlack(duration);
            } else {
                // Default to crossfade
                await this.executeCrossfade(duration);
            }
            
            // Transition complete
            this.currentVideo = 2;
            
            // Update UI
            document.getElementById('currentEpisode').textContent = 'Episode 2';
            
            // Show episode tag after 1.5 seconds
            setTimeout(() => {
                this.showEpisodeTag();
            }, 1500);
            
            // Switch to video 2 time updates
            this.video2.addEventListener('timeupdate', () => {
                const currentTime = this.video2.currentTime;
                this.currentTimeDisplay.textContent = this.formatTime(currentTime);
                
                const duration = this.video2.duration;
                const progress = (currentTime / duration) * 100;
                this.progressFill.style.width = progress + '%';
            });
            
            this.log('✅ Transition complete - Now playing Episode 2');
            
        } catch (error) {
            this.log('❌ Transition failed: ' + error.message, 'error');
        } finally {
            this.isTransitioning = false;
        }
    }
    
    async executeCrossfade(duration) {
        // Video 2: Set to start position
        this.video2.currentTime = this.transitionConfig.video2.start_time;
        this.video2.style.opacity = '0';
        this.video2.volume = 0;
        
        // Start playing video 2
        await this.video2.play();
        
        // Small delay
        await new Promise(resolve => setTimeout(resolve, 50));
        
        // Crossfade
        const startTime = performance.now();
        const durationMs = duration * 1000;
        
        const animate = (currentTime) => {
            const elapsed = currentTime - startTime;
            const progress = Math.min(elapsed / durationMs, 1);
            
            // Ease-in-out cubic
            const eased = progress < 0.5
                ? 4 * progress * progress * progress
                : 1 - Math.pow(-2 * progress + 2, 3) / 2;
            
            // Fade out video 1, fade in video 2
            this.video1.style.opacity = String(1 - eased);
            this.video1.volume = 1 - eased;
            this.video2.style.opacity = String(eased);
            this.video2.volume = eased;
            
            if (progress < 1) {
                requestAnimationFrame(animate);
            } else {
                // Final state
                this.video1.pause();
                this.video1.style.opacity = '0';
                this.video1.volume = 0;
                this.video2.style.opacity = '1';
                this.video2.volume = 1.0;
            }
        };
        
        requestAnimationFrame(animate);
        
        // Wait for transition to complete
        await new Promise(resolve => setTimeout(resolve, durationMs));
    }
    
    async executeFadeInFromBlack(duration) {
        // Video 1: Stop immediately at transition point (no fade)
        this.video1.pause();
        this.video1.style.opacity = '0';
        this.video1.volume = 0;
        
        // Video 2: Set to start position and prepare (muted initially)
        this.video2.currentTime = this.transitionConfig.video2.start_time;
        this.video2.style.opacity = '0';  // Start from black (invisible)
        this.video2.volume = 0;  // Start muted (silent)
        
        // Start playing video 2 (but still invisible and silent)
        await this.video2.play();
        
        // Small delay to ensure video2 is playing smoothly
        await new Promise(resolve => setTimeout(resolve, 50));
        
        // Fade in video 2 from black (both video and audio)
        await this.fadeInFromBlack(this.video2, duration);
    }
    
    async fadeInFromBlack(video, duration) {
        return new Promise((resolve) => {
            const startTime = performance.now();
            const durationMs = duration * 1000;
            
            const animate = (currentTime) => {
                const elapsed = currentTime - startTime;
                const progress = Math.min(elapsed / durationMs, 1);
                
                // Ease-in-out cubic function for smooth fade
                const eased = progress < 0.5
                    ? 4 * progress * progress * progress
                    : 1 - Math.pow(-2 * progress + 2, 3) / 2;
                
                // Fade in both video (opacity) and audio (volume) simultaneously
                video.style.opacity = String(eased);
                video.volume = eased;  // Audio fades in with same curve
                
                if (progress < 1) {
                    requestAnimationFrame(animate);
                } else {
                    // Final state: fully visible and audible
                    video.style.opacity = '1';
                    video.volume = 1.0;
                    resolve();
                }
            };
            
            requestAnimationFrame(animate);
        });
    }
    
    showEpisodeTag() {
        // Slide in the episode tag from right
        this.episodeTag.classList.add('show');
        this.log('📺 Sliding in Episode 2 indicator');
        
        // Slide out after 5 seconds
        setTimeout(() => {
            this.hideEpisodeTag();
        }, 5000);
    }
    
    hideEpisodeTag() {
        // Slide out the episode tag to right
        this.episodeTag.classList.remove('show');
        this.log('📺 Sliding out episode indicator');
    }
    
    play() {
        if (this.currentVideo === 1) {
            this.video1.play();
            this.log('▶️ Playing Episode 1');
        } else {
            this.video2.play();
            this.log('▶️ Playing Episode 2');
        }
    }
    
    pause() {
        this.video1.pause();
        this.video2.pause();
        this.log('⏸️ Paused');
    }
    
    seek(event) {
        if (this.currentVideo !== 1) return;
        
        const rect = this.progressBar.getBoundingClientRect();
        const x = event.clientX - rect.left;
        const percentage = x / rect.width;
        const seekTime = percentage * this.video1.duration;
        
        this.video1.currentTime = seekTime;
        this.log(`⏩ Seeked to ${this.formatTime(seekTime)}`);
        
        // Reset pre-buffer flag if seeking before pre-buffer point
        if (seekTime < this.transitionConfig.prebuffer.start_time) {
            this.hasPreBuffered = false;
        }
    }
    
    jumpToTransition() {
        console.log('Jump to transition clicked');
        console.log('Transition config:', this.transitionConfig);
        
        if (!this.transitionConfig) {
            this.log('⚠️ No transition config loaded', 'warning');
            alert('请等待转场配置加载完成');
            return;
        }
        
        const jumpTime = Math.max(0, this.transitionConfig.video1.transition_time - 10);
        console.log('Jump time calculated:', jumpTime);
        
        this.video1.currentTime = jumpTime;
        this.video1.play();
        this.hasPreBuffered = false;
        
        const mins = Math.floor(jumpTime / 60);
        const secs = Math.floor(jumpTime % 60);
        this.log(`🎯 Jumped to 10 seconds before transition (${mins}:${String(secs).padStart(2, '0')})`);
    }
    
    formatTime(seconds) {
        if (!isFinite(seconds)) return '00:00';
        
        const mins = Math.floor(seconds / 60);
        const secs = Math.floor(seconds % 60);
        return `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
    }
    
    log(message, type = 'info') {
        const entry = document.createElement('div');
        entry.className = 'log-entry' + (type !== 'info' ? ' ' + type : '');
        
        const time = new Date().toLocaleTimeString();
        entry.innerHTML = `<span class="log-time">${time}</span>${message}`;
        
        this.logContainer.insertBefore(entry, this.logContainer.firstChild);
        
        // Keep only last 20 entries
        while (this.logContainer.children.length > 20) {
            this.logContainer.removeChild(this.logContainer.lastChild);
        }
    }
}

// Initialize player when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    window.player = new SeamlessTransitionPlayer();
});

