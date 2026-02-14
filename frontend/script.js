document.addEventListener('DOMContentLoaded', () => {
    // ===== CONFIGURATION =====
   const API_CONFIG = {
    baseUrl: 'http://127.0.0.1:8000',
    timeout: 120000,
    maxFileSize: 10 * 1024 * 1024,
    allowedTypes: ['image/jpeg', 'image/png', 'image/webp', 'image/gif']
};
    const ERROR_MESSAGES = {
        400: '❌ Données invalides. Vérifiez votre saisie.',
        413: '❌ Image trop volumineuse. Limite: 10MB',
        429: '⏸️ Trop de requêtes. Attendez quelques instants.',
        500: '❌ Erreur serveur. Réessayez plus tard.',
        503: '🔧 Service temporairement indisponible.'
    };

    // ===== DOM ELEMENTS =====
    const elements = {
        analyzeBtn: document.getElementById('analyze-btn'),
        resetBtn: document.getElementById('reset-btn'),
        productText: document.getElementById('product-text'),
        productImage: document.getElementById('product-image'),
        dropZone: document.getElementById('drop-zone'),
        resultCard: document.getElementById('result-card'),
        jsonOutput: document.getElementById('json-output'),
        loader: document.getElementById('loader'),
        errorMsg: document.getElementById('error-msg'),
        themeToggle: document.getElementById('theme-toggle'),
        downloadBtn: document.getElementById('download-btn'),
        copyBtn: document.getElementById('copy-btn')
    };

    let currentResult = null;
    let currentImagePreview = null;

    // ===== THEME MANAGEMENT =====
    const ThemeManager = {
        init() {
            const savedTheme = localStorage.getItem('theme') || 'light';
            this.apply(savedTheme);
        },
        
        apply(theme) {
            document.documentElement.setAttribute('data-theme', theme);
            elements.themeToggle.textContent = theme === 'dark' ? '☀️' : '🌙';
            localStorage.setItem('theme', theme);
        },
        
        toggle() {
            const current = document.documentElement.getAttribute('data-theme');
            this.apply(current === 'dark' ? 'light' : 'dark');
        }
    };

    // ===== FILE VALIDATION =====
    const FileValidator = {
        validate(file) {
            if (!file) return true;
            
            // Check file size
            if (file.size > API_CONFIG.maxFileSize) {
                throw new Error('Image trop volumineuse (max 10MB)');
            }
            
            // Check file type
            if (!API_CONFIG.allowedTypes.includes(file.type)) {
                throw new Error('Format non supporté. Utilisez JPG, PNG, WebP ou GIF');
            }
            
            return true;
        }
    };

    // ===== IMAGE PREVIEW =====
    const ImagePreview = {
        create(file) {
            this.remove();
            
            const reader = new FileReader();
            reader.onload = (e) => {
                const container = document.createElement('div');
                container.className = 'image-preview';
                
                const img = document.createElement('img');
                img.src = e.target.result;
                img.alt = 'Preview';
                
                const removeBtn = document.createElement('button');
                removeBtn.className = 'remove-preview';
                removeBtn.innerHTML = '✕';
                removeBtn.onclick = (event) => {
                    event.stopPropagation();
                    this.remove();
                    elements.productImage.value = '';
                };
                
                container.appendChild(img);
                container.appendChild(removeBtn);
                elements.dropZone.appendChild(container);
                
                currentImagePreview = container;
                elements.dropZone.classList.add('has-image');
            };
            reader.readAsDataURL(file);
        },
        
        remove() {
            if (currentImagePreview) {
                currentImagePreview.remove();
                currentImagePreview = null;
                elements.dropZone.classList.remove('has-image');
            }
        },
        
        updatePrompt(file) {
            const prompt = elements.dropZone.querySelector('.drop-zone__prompt');
            if (file && !currentImagePreview) {
                const fileName = file.name.length > 30 
                    ? file.name.substring(0, 27) + '...' 
                    : file.name;
                prompt.textContent = `✅ ${fileName}`;
            } else if (!file && !currentImagePreview) {
                prompt.textContent = '📸 Glissez une image ici ou cliquez pour uploader';
            }
        }
    };

    // ===== TOAST NOTIFICATIONS =====
    const Toast = {
        show(message, type = 'info', duration = 3000) {
            const toast = document.createElement('div');
            toast.className = `toast toast-${type}`;
            
            const icon = {
                success: '✅',
                error: '❌',
                warning: '⚠️',
                info: 'ℹ️'
            }[type] || 'ℹ️';
            
            toast.innerHTML = `<span class="toast-icon">${icon}</span><span>${message}</span>`;
            document.body.appendChild(toast);
            
            setTimeout(() => toast.classList.add('show'), 10);
            setTimeout(() => {
                toast.classList.remove('show');
                setTimeout(() => toast.remove(), 300);
            }, duration);
        }
    };

    // ===== API CLIENT =====
    const APIClient = {
        async analyze(text, image) {
            const formData = new FormData();
            if (text) formData.append('text', text);
            if (image) formData.append('image', image);

            const controller = new AbortController();
            const timeoutId = setTimeout(() => controller.abort(), API_CONFIG.timeout);

            try {
                const response = await fetch(`${API_CONFIG.baseUrl}/analyze`, {
                    method: 'POST',
                    body: formData,
                    signal: controller.signal
                });

                clearTimeout(timeoutId);

                if (!response.ok) {
                    const errorMsg = ERROR_MESSAGES[response.status] || 
                                   `Erreur serveur: ${response.status}`;
                    throw new Error(errorMsg);
                }

                return await response.json();
            } catch (err) {
                clearTimeout(timeoutId);
                
                if (err.name === 'AbortError') {
                    throw new Error('⏱️ La requête a dépassé le délai d\'attente. Réessayez.');
                }
                if (err.message.includes('Failed to fetch')) {
                    throw new Error('🔌 Impossible de contacter le serveur. Vérifiez que le backend est lancé.');
                }
                throw err;
            }
        }
    };

    // ===== UI STATE MANAGER =====
    const UIState = {
        showLoading() {
            elements.errorMsg.classList.add('hidden');
            elements.resultCard.classList.add('hidden');
            elements.loader.classList.remove('hidden');
            elements.analyzeBtn.disabled = true;
            elements.analyzeBtn.textContent = '⏳ Analyse en cours...';
        },
        
        hideLoading() {
            elements.loader.classList.add('hidden');
            elements.analyzeBtn.disabled = false;
            elements.analyzeBtn.textContent = '✨ Analyser le Produit';
        },
        
        showError(message) {
            elements.errorMsg.textContent = message;
            elements.errorMsg.classList.remove('hidden');
            elements.resultCard.classList.add('hidden');
            this.hideLoading();
        },
        
        showResult(data) {
            currentResult = data;
            elements.jsonOutput.textContent = JSON.stringify(data, null, 2);
            elements.resultCard.classList.remove('hidden');
            elements.errorMsg.classList.add('hidden');
            this.hideLoading();
            Toast.show('Analyse terminée avec succès!', 'success');
        },
        
        reset() {
            elements.productText.value = '';
            elements.productImage.value = '';
            ImagePreview.remove();
            ImagePreview.updatePrompt(null);
            elements.resultCard.classList.add('hidden');
            elements.errorMsg.classList.add('hidden');
            currentResult = null;
            elements.analyzeBtn.disabled = false;
            elements.analyzeBtn.textContent = '✨ Analyser le Produit';
            localStorage.removeItem('productText');
        }
    };

    // ===== AUTO-SAVE MANAGER =====
    const AutoSave = {
        interval: null,
        
        start() {
            this.interval = setInterval(() => {
                const text = elements.productText.value.trim();
                if (text) {
                    localStorage.setItem('productText', text);
                }
            }, 5000);
        },
        
        restore() {
            const savedText = localStorage.getItem('productText');
            if (savedText) {
                elements.productText.value = savedText;
                Toast.show('Texte restauré depuis la sauvegarde', 'info', 2000);
            }
        },
        
        stop() {
            if (this.interval) {
                clearInterval(this.interval);
            }
        }
    };

    // ===== FILE EXPORT =====
    const FileExport = {
        downloadJSON(data) {
            try {
                const jsonString = JSON.stringify(data, null, 2);
                const blob = new Blob([jsonString], { type: 'application/json' });
                const url = URL.createObjectURL(blob);
                const link = document.createElement('a');
                link.href = url;
                link.download = `produit_${new Date().toISOString().split('T')[0]}_${Date.now()}.json`;
                document.body.appendChild(link);
                link.click();
                document.body.removeChild(link);
                URL.revokeObjectURL(url);
                Toast.show('Fichier téléchargé avec succès!', 'success');
            } catch (err) {
                Toast.show('Erreur lors du téléchargement', 'error');
            }
        },
        
        copyToClipboard(data) {
            try {
                const jsonString = JSON.stringify(data, null, 2);
                navigator.clipboard.writeText(jsonString).then(() => {
                    Toast.show('✅ Copié dans le presse-papier!', 'success');
                }).catch(() => {
                    Toast.show('Erreur lors de la copie', 'error');
                });
            } catch (err) {
                Toast.show('Erreur lors de la copie', 'error');
            }
        }
    };

    // ===== EVENT HANDLERS =====
    
    // Theme toggle
    elements.themeToggle.addEventListener('click', () => ThemeManager.toggle());

    // Drop zone interactions
    elements.dropZone.addEventListener('click', () => elements.productImage.click());

    elements.dropZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        e.stopPropagation();
        elements.dropZone.classList.add('drop-zone--over');
    });

    ['dragleave', 'dragend'].forEach(type => {
        elements.dropZone.addEventListener(type, (e) => {
            e.preventDefault();
            e.stopPropagation();
            elements.dropZone.classList.remove('drop-zone--over');
        });
    });

    elements.dropZone.addEventListener('drop', (e) => {
        e.preventDefault();
        e.stopPropagation();
        elements.dropZone.classList.remove('drop-zone--over');
        
        if (e.dataTransfer.files.length) {
            const file = e.dataTransfer.files[0];
            try {
                if (file.type.startsWith('image/')) {
                    FileValidator.validate(file);
                    elements.productImage.files = e.dataTransfer.files;
                    ImagePreview.create(file);
                    ImagePreview.updatePrompt(file);
                } else {
                    Toast.show('Veuillez déposer une image valide', 'error');
                }
            } catch (err) {
                Toast.show(err.message, 'error');
            }
        }
    });

    elements.productImage.addEventListener('change', () => {
        if (elements.productImage.files.length) {
            const file = elements.productImage.files[0];
            try {
                FileValidator.validate(file);
                ImagePreview.create(file);
                ImagePreview.updatePrompt(file);
            } catch (err) {
                Toast.show(err.message, 'error');
                elements.productImage.value = '';
            }
        }
    });

    // Analyze button
    elements.analyzeBtn.addEventListener('click', async () => {
        const text = elements.productText.value.trim();
        const image = elements.productImage.files[0];

        // Validation
        if (!text && !image) {
            UIState.showError('❌ Veuillez fournir au moins un texte ou une image.');
            return;
        }

        try {
            // Validate file if present
            if (image) {
                FileValidator.validate(image);
            }

            UIState.showLoading();

            // API Call
            const result = await APIClient.analyze(text, image);

            if (result.success && result.data) {
                if (result.data.insufficient_data) {
                    UIState.showError('⚠️ Les informations fournies sont insuffisantes pour générer une fiche produit complète. Veuillez ajouter plus de texte ou une image plus claire.');
                } else {
                    UIState.showResult(result.data);
                }
            } else {
                UIState.showError(`❌ ${result.error || 'Une erreur inconnue est survenue.'}`);
            }
        } catch (err) {
            console.error('Error:', err);
            UIState.showError(err.message);
        }
    });

    // Reset button
    elements.resetBtn.addEventListener('click', () => UIState.reset());

    // Download button
    elements.downloadBtn.addEventListener('click', () => {
        if (!currentResult) {
            Toast.show('Aucun résultat à télécharger', 'warning');
            return;
        }
        FileExport.downloadJSON(currentResult);
    });

    // Copy button
    if (elements.copyBtn) {
        elements.copyBtn.addEventListener('click', () => {
            if (!currentResult) {
                Toast.show('Aucun résultat à copier', 'warning');
                return;
            }
            FileExport.copyToClipboard(currentResult);
        });
    }

    // Keyboard shortcuts
    document.addEventListener('keydown', (e) => {
        // Ctrl+Enter or Cmd+Enter to analyze
        if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
            if (!elements.analyzeBtn.disabled) {
                elements.analyzeBtn.click();
            }
        }
        // Escape to reset
        if (e.key === 'Escape') {
            elements.resetBtn.click();
        }
    });

    // ===== INITIALIZATION =====
    ThemeManager.init();
    AutoSave.restore();
    AutoSave.start();

    // Cleanup on page unload
    window.addEventListener('beforeunload', () => {
        AutoSave.stop();
    });
});