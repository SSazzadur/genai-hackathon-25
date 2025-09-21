export interface TripFormData {
	traveler_name: string;
	origin_city: string;
	cities: string[];
	start_date: string;
	end_date: string;
	budget_total: number;
	currency: string;
	themes: string[];
	pace: "slow" | "balanced" | "fast";
	language: string;
}

export interface ProgressUpdate {
	type: "progress";
	data: {
		current_agent: string;
		current_tool: string;
		current_task: string;
		completed_tasks: string[];
		progress_percent: number;
		total_tasks: number;
	};
	timestamp: number;
}

export interface TripPlanResult {
	trip_planner_result: {
		traveler_info: {
			name: string;
			preferences: string[];
			budget: number;
			currency: string;
		};
		trip_summary: {
			title: string;
			description: string;
			total_days: number;
			cities: string[];
			themes: string[];
			estimated_total: number;
			highlights: string[];
		};
		days: Array<{
			date: string;
			city: string;
			weather_condition: string;
			a_plan: Array<{
				time_start: string;
				time_end: string;
				activity: string;
				type: string;
				cost: number;
				place_id?: string;
			}>;
			b_plan_weather: Array<{
				time_start: string;
				time_end: string;
				activity: string;
				type: string;
				cost: number;
				place_id?: string;
			}>;
			daily_cost: number;
			highlights: string[];
			local_tips: string[];
		}>;
		accommodations: Array<{
			name: string;
			city: string;
			type: string;
			price_per_night: number;
			amenities: string[];
			rating: number;
			description: string;
		}>;
		transportation: Array<{
			type: string;
			from: string;
			to: string;
			departure: string;
			arrival: string;
			cost: number;
			duration: string;
			provider: string;
		}>;
		budget_breakdown: Array<{
			category: string;
			amount: number;
			percentage: number;
		}>;
		travel_tips: Array<{
			category: string;
			tips: string[];
		}>;
		packing_list: string[];
		local_cuisine: Array<{
			city: string;
			must_try: string[];
			restaurants: Array<{
				name: string;
				specialty: string;
				price_range: string;
			}>;
		}>;
		cultural_insights: Array<{
			city: string;
			insights: string[];
			etiquette: string[];
		}>;
		emergency_info: Array<{
			city: string;
			important_numbers: Array<{
				service: string;
				number: string;
			}>;
			hospitals: string[];
			embassies: string[];
		}>;
	};
}

export const TRAVEL_THEMES = [
	"heritage",
	"food",
	"adventure",
	"nature",
	"culture",
	"beach",
	"shopping",
	"nightlife",
	"spiritual",
	"wildlife",
] as const;

export const CURRENCIES = [
	{ code: "INR", name: "Indian Rupee", symbol: "₹" },
	{ code: "USD", name: "US Dollar", symbol: "$" },
	{ code: "EUR", name: "Euro", symbol: "€" },
	{ code: "GBP", name: "British Pound", symbol: "£" },
	{ code: "JPY", name: "Japanese Yen", symbol: "¥" },
] as const;

export const LANGUAGES = [
	{ code: "en", name: "English" },
	{ code: "hi", name: "Hindi" },
	{ code: "es", name: "Spanish" },
	{ code: "fr", name: "French" },
	{ code: "de", name: "German" },
] as const;
